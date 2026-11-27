"""Checks generated diagrams for overlapping and clipped text.

ArchiMate (static, from the exchange XML):
  * a box whose label needs more height than the box has (the label is clipped or runs over the next box)
  * a container's label running into a child box
  * sibling boxes that overlap, and child boxes that stick out of their parent

Text is measured with Segoe UI 9 pt (Archi's default on Windows), falling back to Arial and then to an
average character width. Archi on other systems uses another font, so the check keeps a safety margin.

Mermaid (rendered, see check_mermaid_html): the page is rendered in headless Edge or Chrome and every
label's bounding box is compared with the others and with its own node.

    python diagram_check.py archimate dist/web/output/archimate/OFC_ERP_C2C_archimate.xml [...]
    python diagram_check.py mermaid dist/web/output/by_application/OFC/ERP/C2C/ERP_C2C_review.md [...]
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

NS = "{http://www.opengroup.org/xsd/archimate/3.0/}"
XSI_TYPE = "{http://www.w3.org/2001/XMLSchema-instance}type"
FONT_PX = 12          # Segoe UI 9 pt at 96 dpi
LINE_H = 16           # line height Archi uses for that font
PAD_X, PAD_Y = 6, 4   # inner margin between the border and the text
NO_LABEL = {"OrJunction", "AndJunction"}
# Archi 5.7 draws a Business Process as an arrow (ProcessFigureDelegate), not a rectangle.
# The filled shaft is the left 70% of the width and the middle 60% of the height. Text and
# nested boxes that use the full rectangle are clipped by the arrow and the top and bottom notches.
SHAFT_W = 0.7
SHAFT_TOP = 0.2
SHAFT_H = 0.6
ICON_W = 20           # rectangle figures keep the ArchiMate icon clear of the label

_FONT = [None, False]


def _font():
    if _FONT[1]:
        return _FONT[0]
    _FONT[1] = True
    try:
        from PIL import ImageFont
        for name in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf",
                     "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
            if Path(name).exists():
                _FONT[0] = ImageFont.truetype(name, FONT_PX)
                break
    except Exception:
        _FONT[0] = None
    return _FONT[0]


def text_width(s: str) -> float:
    f = _font()
    if f is None:
        return len(s) * FONT_PX * 0.55
    return f.getlength(s)


def wrap(text: str, width: float) -> list[str]:
    """Greedy word wrap; a word wider than the line is broken."""
    lines: list[str] = []
    for para in str(text).split("\n"):
        cur = ""
        for word in para.split(" "):
            trial = word if not cur else cur + " " + word
            if text_width(trial) <= width:
                cur = trial
                continue
            if cur:
                lines.append(cur)
            while text_width(word) > width and len(word) > 1:
                k = len(word)
                while k > 1 and text_width(word[:k]) > width:
                    k -= 1
                lines.append(word[:k])
                word = word[k:]
            cur = word
        lines.append(cur)
    return lines


def needed_height(text: str, width: float) -> tuple[int, int]:
    n = len(wrap(text, max(width - 2 * PAD_X, 10)))
    return n, n * LINE_H + 2 * PAD_Y


def text_width_for(kind: str, box_width: float) -> float:
    """Width Archi gives the label inside this figure."""
    if kind == "BusinessProcess":
        return box_width * SHAFT_W
    if kind == "Label":
        return box_width
    return max(box_width - ICON_W, 20)


def text_height_for(kind: str, box_height: float) -> float:
    """Height Archi gives the label inside this figure."""
    if kind == "BusinessProcess":
        return box_height * SHAFT_H
    return box_height


def shaft_rect(x: float, y: float, w: float, h: float) -> tuple[int, int, int, int]:
    """The filled part of a Business Process arrow, in the same integers Archi stores."""
    return (round(x), round(y + h * SHAFT_TOP), round(w * SHAFT_W), round(h * SHAFT_H))


def fit_figure(kind: str, text: str, widths, min_h: int, max_lines: int = 4) -> tuple[int, int]:
    """Smallest width whose Archi figure can hold `text`, then the height that figure needs."""
    def at(width: int) -> tuple[int, int]:
        lines, need = needed_height(text, text_width_for(kind, width))
        if kind == "BusinessProcess":
            height = max(min_h, math.ceil(need / SHAFT_H))
        else:
            height = max(min_h, need)
        return lines, height

    for width in widths:
        lines, height = at(int(width))
        if lines <= max_lines:
            return int(width), height
    width = int(widths[-1])
    return width, at(width)[1]


def _rect(n):
    return (int(n.get("x")), int(n.get("y")), int(n.get("w")), int(n.get("h")))


def _inter(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return min(ax + aw, bx + bw) - max(ax, bx) > 0 and min(ay + ah, by + bh) - max(ay, by) > 0


def check_archimate(path: Path) -> list[str]:
    root = ET.parse(path).getroot()
    names, types = {}, {}
    for el in root.iter(NS + "element"):
        nm = el.find(NS + "name")
        names[el.get("identifier")] = nm.text if nm is not None and nm.text else ""
        types[el.get("identifier")] = el.get(XSI_TYPE)
    issues: list[str] = []
    for view in root.iter(NS + "view"):
        vname = view.find(NS + "name").text

        def walk(node, parent_rect, parent_kind):
            r = _rect(node)
            node_kind = node.get(XSI_TYPE)
            ref = node.get("elementRef")
            if node_kind == "Label":
                text = ""
                lab = node.find(NS + "label")
                if lab is not None and lab.text:
                    text = lab.text
                kind = "Label"
            else:
                kind = types.get(ref, "")
                text = names.get(ref, "") if kind not in NO_LABEL else ""
            kids = [k for k in node.findall(NS + "node")]
            where = f"{vname}: '{text[:50]}'"
            if text:
                n, need = needed_height(text, text_width_for(kind, r[2]))
                room = text_height_for(kind, r[3])
                if not kids and need > room + 1:
                    issues.append(f"CLIPPED  {where} needs {need}px ({n} lines) in a {r[2]}x{r[3]} {kind} box")
                if kids:
                    top = min(_rect(k)[1] for k in kids)
                    if r[1] + need > top + 1:
                        issues.append(f"HEADER   {where} label needs {need}px ({n} lines) but children start "
                                      f"{top - r[1]}px below the top")
            if parent_rect and not (r[0] >= parent_rect[0] and r[1] >= parent_rect[1]
                                    and r[0] + r[2] <= parent_rect[0] + parent_rect[2]
                                    and r[1] + r[3] <= parent_rect[1] + parent_rect[3]):
                issues.append(f"OUTSIDE  {where} sticks out of its parent")
            rects = [(k, _rect(k)) for k in kids]
            for i in range(len(rects)):
                for j in range(i + 1, len(rects)):
                    if _inter(rects[i][1], rects[j][1]):
                        issues.append(f"OVERLAP  {vname}: two boxes overlap at {rects[i][1][:2]} and {rects[j][1][:2]}")
            for k in kids:
                walk(k, r, kind)

        tops = view.findall(NS + "node")
        rects = [(k, _rect(k)) for k in tops]
        for i in range(len(rects)):
            for j in range(i + 1, len(rects)):
                if _inter(rects[i][1], rects[j][1]):
                    issues.append(f"OVERLAP  {vname}: two top-level boxes overlap")
        for t in tops:
            walk(t, None, "")
    return issues


# ----------------------------------------------------------------------------- Mermaid

CHECK_JS = r"""
(async () => {
  const out = {diagrams: 0, issues: []};
  const blocks = JSON.parse(document.getElementById('blocks').textContent);
  mermaid.initialize({startOnLoad: false, securityLevel: 'loose', theme: 'neutral'});
  for (let i = 0; i < blocks.length; i++) {
    const host = document.createElement('div');
    host.style.cssText = 'position:absolute;left:0;top:0;visibility:hidden';
    document.body.appendChild(host);
    let svg;
    try { svg = (await mermaid.render('d' + i, blocks[i].code)).svg; }
    catch (e) { out.issues.push(blocks[i].name + ': does not render: ' + String(e).slice(0, 120)); continue; }
    host.innerHTML = svg;
    out.diagrams++;
    const root = host.querySelector('svg');
    const want = (blocks[i].code.match(/^\s*click\s/gm) || []).length;
    const got = root.querySelectorAll('a').length;
    if (want !== got) out.issues.push(blocks[i].name + ': ' + want + ' click directives but ' + got + ' clickable boxes');
    const boxes = [];
    root.querySelectorAll('.node, .cluster-label, .edgeLabel, .label').forEach(n => {
      const t = (n.textContent || '').trim();
      if (!t) return;
      const el = n.querySelector('foreignObject > div, .nodeLabel, span') || n;
      const r = el.getBoundingClientRect();
      if (r.width < 1 || r.height < 1) return;
      boxes.push({t: t.slice(0, 40), x: r.left, y: r.top, w: r.width, h: r.height, kind: n.getAttribute('class') || ''});
    });
    // de-duplicate nested matches (a .node also matches its inner .label)
    const uniq = [];
    for (const b of boxes) if (!uniq.some(u => u.t === b.t && Math.abs(u.x - b.x) < 2 && Math.abs(u.y - b.y) < 2)) uniq.push(b);
    for (let a = 0; a < uniq.length; a++) for (let b = a + 1; b < uniq.length; b++) {
      const p = uniq[a], q = uniq[b];
      const ox = Math.min(p.x + p.w, q.x + q.w) - Math.max(p.x, q.x);
      const oy = Math.min(p.y + p.h, q.y + q.h) - Math.max(p.y, q.y);
      if (ox > 2 && oy > 2) out.issues.push(blocks[i].name + ': text overlaps: "' + p.t + '" and "' + q.t + '" (' + Math.round(ox) + 'x' + Math.round(oy) + 'px)');
    }
    // text wider or taller than its own node shape
    root.querySelectorAll('.node').forEach(n => {
      const shape = n.querySelector('rect, polygon, path, circle, ellipse');
      const lab = n.querySelector('foreignObject > div, .nodeLabel, span');
      if (!shape || !lab) return;
      const s = shape.getBoundingClientRect(), l = lab.getBoundingClientRect();
      if (l.width > s.width + 2 || l.height > s.height + 2)
        out.issues.push(blocks[i].name + ': text exceeds its box: "' + (lab.textContent || '').trim().slice(0, 40) + '"');
    });
    host.remove();
  }
  document.title = 'DONE';
  const pre = document.createElement('pre'); pre.id = 'result'; pre.textContent = JSON.stringify(out);
  document.body.appendChild(pre);
})();
"""


def find_browser() -> str | None:
    for p in ("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
              "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
              "C:/Program Files/Google/Chrome/Application/chrome.exe",
              "/usr/bin/google-chrome", "/usr/bin/chromium"):
        if Path(p).exists():
            return p
    return None


def mermaid_blocks(md_path: Path) -> list[dict]:
    text = md_path.read_text(encoding="utf-8")
    blocks = []
    for i, m in enumerate(re.finditer(r"```mermaid\n(.*?)```", text, flags=re.S)):
        code = m.group(1)
        before = text[:m.start()].rstrip().split("\n")
        head = next((ln for ln in reversed(before) if ln.startswith("#")), f"block {i + 1}")
        blocks.append({"name": f"{md_path.name} {head.lstrip('# ').strip()[:50]}", "code": code})
    return blocks


def check_mermaid(blocks: list[dict], mermaid_js: Path, timeout: int = 180) -> list[str]:
    browser = find_browser()
    if browser is None:
        return ["no Edge or Chrome found; Mermaid check skipped"]
    blocks_json = json.dumps(blocks).replace('</', '<\\/')
    page = ("<!doctype html><meta charset='utf-8'><body>"
            f"<script id='blocks' type='application/json'>{blocks_json}</script>"
            f"<script src='{mermaid_js.resolve().as_uri()}'></script><script>{CHECK_JS}</script></body>")
    td = tempfile.mkdtemp(prefix="mmcheck")
    try:
        f = Path(td) / "check.html"
        f.write_text(page, encoding="utf-8")
        script = Path(__file__).with_name("mermaid_check.mjs")
        import socket
        reason = ""
        for attempt in (1, 2):  # the browser start-up fails now and then; one retry, then say why
            with socket.socket() as sk:
                sk.bind(("127.0.0.1", 0))
                port = sk.getsockname()[1]
            try:
                proc = subprocess.run(["node", "--experimental-websocket", str(script), browser, str(f), str(Path(td) / f"profile{attempt}"), str(port)],
                                      capture_output=True, text=True, timeout=timeout)
            except subprocess.TimeoutExpired:
                reason = f"Mermaid check timed out after {timeout}s (attempt {attempt})"
                continue
            except OSError as e:
                return [f"Mermaid check could not start node: {e}"]
            if proc.returncode == 0 and proc.stdout.strip():
                try:
                    data = json.loads(proc.stdout)
                except ValueError:
                    reason = f"Mermaid check returned unreadable output (attempt {attempt}): {proc.stdout[-200:]!r}"
                    continue
                return data["issues"] + ([] if data["diagrams"] == len(blocks)
                                         else [f"rendered {data['diagrams']} of {len(blocks)}"])
            detail = (proc.stderr.strip() or proc.stdout.strip() or "no output")[-300:]
            reason = f"Mermaid check failed with exit code {proc.returncode} (attempt {attempt}): {detail}"
        return [reason]
    finally:
        import shutil
        shutil.rmtree(td, ignore_errors=True)


def check_links(md_path: Path) -> list[str]:
    """Every click target of every Mermaid block must exist: an anchor in this page, or a file (and anchor) beside it."""
    text = md_path.read_text(encoding="utf-8")
    bad, cache = [], {}

    def anchors(path: Path):
        if path not in cache:
            cache[path] = set(re.findall(r'<a id="([^"]+)"', path.read_text(encoding="utf-8")))
        return cache[path]

    for m in re.finditer(r'^\s*click\s+\S+\s+href\s+"([^"]+)"', text, flags=re.M):
        href = m.group(1)
        target, _, frag = href.partition("#")
        path = md_path if not target else (md_path.parent / target)
        if not path.exists():
            bad.append(f"{md_path.name}: click target {href} - file not found")
        elif frag and frag not in anchors(path):
            bad.append(f"{md_path.name}: click target {href} has no anchor")
    return bad


def main(argv=None):
    argv = argv or sys.argv[1:]
    if len(argv) < 2 or argv[0] not in ("archimate", "mermaid"):
        print(__doc__)
        return 2
    bad = 0
    mjs = Path(__file__).resolve().parents[1] / "viewer" / "static" / "mermaid.min.js"
    for p in map(Path, argv[1:]):
        if argv[0] == "archimate":
            issues = check_archimate(p)
        else:
            issues = check_links(p) + check_mermaid(mermaid_blocks(p), mjs)
        print(f"{p.name}: {len(issues)} issue(s)")
        for i in issues[:60]:
            print("  ", i)
        bad += bool(issues)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
