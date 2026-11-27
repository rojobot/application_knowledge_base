#!/usr/bin/env python3
"""Hide an application on one site, and redact its name everywhere else (site_visibility.yaml `hidden_in` and `redact`).

    python local/viewer/visibility.py --site lite dist/web-lite      run the leak guard on a built site (exit 1 on a leak)
    python local/viewer/visibility.py --site lite --pillars my.yaml dist/web-lite dist/rex-hub   a merged pillars file

The rules come from two files: the grouping (applications, pillars, modules) is REX content, applications.yaml in the
content root (content_root.CONTENT), and the publishing rules (`hidden_in`, `redact`, by application id) are the Hub's
site_visibility.yaml next to this file. load_rules() merges them into one pillars document (each application with its
hidden_in and redact), the shape pillars.yaml had before the split; pillars_doc() is what every reader calls.

The sites are `local` (the viewer, server.py), `full` (dist/web) and `lite` (dist/web-lite, the WordPress site). One
Visibility object, made from the pillars document for one site, decides everything: which applications and modules are left out
(hidden_apps, hidden_modules), how text that mentions them is rewritten (redact), how their lanes are named (lane_label),
how a download is published (copy_out: redacted, or left out) and whether a built site still names them (find_leaks, the
leak guard). Every page and published file goes through it; nothing else checks for a particular application.

An application hidden on a site has a rule: its terms (`redact.terms`, by default its ID and name), its module IDs (from
applications.yaml), its lane role keys (`redact.lanes`), its label (`redact.as`, by default "Other system") and an allowlist of
words that merely contain a term (`redact.allow`, for example possess for POSSE).

Redaction is whole-word and longest first: a letter or digit next to a term makes it part of a longer word, so "Beehive"
is left alone; an underscore does not, so identifiers such as SYS_BEE become SYS_Other_system (spaces as underscores),
which keeps them valid in Mermaid, XML and file names. A lane role key is replaced as a whole identifier (each key its own
identifier), and a module ID by the identifier form of the label.

The leak guard does not use the redaction pattern. It fails closed: any case-insensitive occurrence of a term, module ID
or lane key is a leak unless it lies inside an allowlisted word. Text is read as UTF-16 (with a byte-order mark only),
else UTF-8, else Latin-1 (so cp1252 text is searched too); a UTF-16 file that does not decode, an Office file or zip that
cannot be opened, and a file type it cannot read are failures (images, fonts and video are checked by
name only, and so are PDFs, which are listed in name_checked).
"""
from __future__ import annotations

import argparse
import html
import os
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import yaml

from content_root import CONTENT

HERE = Path(__file__).resolve().parent
APPLICATIONS = CONTENT / "applications.yaml"    # REX: applications, pillars, modules
SITE_RULES = HERE / "site_visibility.yaml"      # the Hub: hidden_in and redact by application id
SITES = ("local", "full", "lite")
DEFAULT_LABEL = "Other system"

# What the leak guard reads as text, opens as a zip archive (Office files keep their text in XML inside), or checks by
# name only. Anything else is a failure.
TEXT_SUFFIXES = {".html", ".htm", ".json", ".csv", ".md", ".txt", ".js", ".css", ".svg", ".xml", ".bpmn", ".yaml", ".yml",
                 ".config", ".php", ".mmd", ".rels", ".vml"}
ZIP_SUFFIXES = {".xlsx", ".xlsm", ".docx", ".pptx", ".vsdx", ".zip"}
BINARY_OK = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".tif", ".tiff", ".woff", ".woff2", ".ttf", ".otf",
             ".eot", ".mp4", ".webm", ".mov", ".m4v", ".mp3", ".wav"}
# Binary parts inside Office files (printer settings, embedded pictures), checked by name only.
ZIP_BINARY_OK = BINARY_OK | {".bin", ".emf", ".wmf"}
NAME_ONLY = {".pdf"}
# Text files whose terms are replaced on publication; Office files that are rewritten (rule 6). Others are left out.
REDACTED_SUFFIXES = {".html", ".htm", ".json", ".csv", ".md", ".txt", ".bpmn", ".svg", ".mmd"}
OFFICE_REDACT = {".xlsx", ".xlsm", ".docx", ".pptx", ".vsdx"}
UNSAFE_LABEL = re.compile(r"""["'\\<>&]""")


XML_PARTS = {".xml", ".rels", ".vml"}


def xml_text(xml: str) -> str:
    """The text of an XML part with every tag removed and the entities unescaped (runs joined)."""
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def decode_text(data: bytes):
    """(text, encoding) for a file's bytes, or (None, None) when it cannot be read. UTF-16 only with a byte-order mark;
    otherwise strict UTF-8; otherwise Latin-1, which reads every byte (cp1252 and other 8-bit text keep their letters, so
    a term in them is still found)."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            return data.decode("utf-16"), "utf-16"
        except UnicodeDecodeError:
            return None, None
    try:
        return data.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        return data.decode("latin-1"), "latin-1"


def decode_strict(data: bytes) -> list | None:
    """The texts to search in a file's bytes (see decode_text): one text, or None for an unreadable file."""
    text, _encoding = decode_text(data)
    return None if text is None else [text]

RULE_KEYS = ("hidden_in", "redact")
NEUTRAL_SOURCE = "visibility rules"


def load_rules(applications: Path, site_rules: Path) -> dict:
    """The grouping (REX applications.yaml) with each application's hidden_in and redact (BPH site_visibility.yaml)
    merged in: the document pillars.yaml used to hold. Only hidden_in and redact are merged; any other key, or an
    application that applications.yaml does not list, is a ValueError."""
    doc = yaml.safe_load(applications.read_text(encoding="utf-8"))
    rules = (yaml.safe_load(site_rules.read_text(encoding="utf-8")) or {}).get("applications") or {}
    known = {app["id"] for app in doc.get("applications") or []}
    for app_id, own in rules.items():
        if app_id not in known:
            raise ValueError(f"{site_rules.name}: {app_id} is not an application in {applications.name}")
        for key in (own or {}):
            if key not in RULE_KEYS:
                raise ValueError(f"{site_rules.name}: {app_id} has {key!r}; only {', '.join(RULE_KEYS)} are allowed "
                                 f"(the grouping is in {applications.name})")
    for app in doc.get("applications") or []:
        own = rules.get(app["id"]) or {}
        app.update({k: own[k] for k in RULE_KEYS if k in own})
    return doc


def rules_source(path: Path | None = None) -> str:
    """The file name to put in an error: the --pillars file, or site_visibility.yaml for the default merge."""
    return SITE_RULES.name if path is None else Path(path).name


def pillars_doc(path: Path | None = None) -> dict:
    """The pillars document every reader uses. None: applications.yaml in the content root merged with
    site_visibility.yaml (load_rules). A path (export_static.py --pillars, tests): that file read whole, in the merged
    format (applications with hidden_in and redact inline)."""
    if path is None:
        return load_rules(APPLICATIONS, SITE_RULES)
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}


class Visibility:
    def __init__(self, site: str = "local", hidden_apps=(), hidden_modules=(), hidden_pillars=(), rules=(),
                 source: str = NEUTRAL_SOURCE):
        """rules: one dict per hidden application: {app, terms, label, lanes, allow, modules}. source: the file the
        rules came from, named in error messages."""
        if site not in SITES:
            raise ValueError(f"site must be one of {', '.join(SITES)}, not {site!r}")
        self.site = site
        self.hidden_apps = set(hidden_apps)
        self.hidden_modules = set(hidden_modules)
        self.hidden_pillars = set(hidden_pillars)
        self.rules = [dict(r) for r in rules]
        self.omitted = []        # downloads a build left out (copy_out); the build log lists them
        self.name_checked = []   # files the last find_leaks checked by name only (PDFs)
        self.labels = list(dict.fromkeys(r["label"] for r in self.rules))
        self.app_labels = {r["app"]: r["label"] for r in self.rules}
        self._label = {}
        self._lanes = {}         # role key -> label
        self._lane_ids = {}      # role key -> its identifier on the site
        used = {}
        for rule in self.rules:
            label = rule["label"]
            if UNSAFE_LABEL.search(label):
                raise ValueError(f"{source}: {rule['app']} redact label {label!r} may not contain ' \" \\ < > or &")
            for term in rule["terms"]:
                self._label[self._norm(term)] = label
            ident = label.replace(" ", "_")
            for key in rule["lanes"]:
                self._lanes[key] = label
                used[ident] = used.get(ident, 0) + 1
                self._lane_ids[key] = ident if used[ident] == 1 else f"{ident}_{used[ident]}"
            for module in rule["modules"]:
                self._label[self._norm(module)] = label
        self.terms = sorted({t for r in self.rules for t in r["terms"]}, key=lambda t: (-len(t), t.casefold()))
        self.guard_terms = sorted({t for r in self.rules for t in r["terms"] + r["modules"] + r["lanes"]},
                                  key=lambda t: (-len(t), t.casefold()))
        self._pattern = self._words(self.terms, r"(?<![A-Za-z0-9])", r"(?![A-Za-z0-9])")
        modules = sorted({m for r in self.rules for m in r["modules"]}, key=len, reverse=True)
        self._module_pattern = self._words(modules, r"(?<![A-Za-z0-9])", r"(?![A-Za-z0-9])")
        self._lane_pattern = self._words(sorted(self._lane_ids, key=len, reverse=True), r"(?<![A-Za-z0-9])",
                                         r"(?![A-Za-z0-9])", flags=0)
        self._guards = []
        for rule in self.rules:
            terms = sorted(set(rule["terms"] + rule["modules"] + rule["lanes"]), key=lambda t: (-len(t), t.casefold()))
            allow = [re.compile(re.escape(a), re.IGNORECASE) for a in rule["allow"] if a]
            self._guards.append(([(t, re.compile(re.escape(t), re.IGNORECASE)) for t in terms], allow))
        for label in self.labels:
            if self.guard_hits(label) or self.guard_hits(label.replace(" ", "_")):
                raise ValueError(f"{source}: the redact label {label!r} contains one of the terms it replaces")

    @staticmethod
    def _norm(term: str) -> str:
        return " ".join(term.split()).casefold()

    @staticmethod
    def _words(words, before, after, flags=re.IGNORECASE):
        if not words:
            return None
        body = "|".join(r"\s+".join(re.escape(part) for part in w.split()) for w in words)
        return re.compile(rf"{before}(?:{body}){after}", flags)

    @classmethod
    def from_pillars(cls, pillars: dict, site: str, source: str = NEUTRAL_SOURCE) -> "Visibility":
        """From the pillars document (pillars_doc). An application is hidden on a site when `hidden_in` lists that site."""
        if site not in SITES:
            raise ValueError(f"site must be one of {', '.join(SITES)}, not {site!r}")
        apps, modules, pillar_ids, rules = set(), set(), set(), []
        for app in (pillars or {}).get("applications") or []:
            where = app.get("hidden_in") or []
            bad = [s for s in where if s not in SITES]
            if bad:
                raise ValueError(f"{source}: {app['id']} hidden_in has {bad}; use any of {', '.join(SITES)}")
            if site not in where:
                continue
            apps.add(app["id"])
            own = []
            for pillar in app.get("pillars") or []:
                pillar_ids.add(pillar["id"])
                own += [str(m) for m in pillar.get("modules") or []]
            modules.update(own)
            redact = app.get("redact") or {}
            terms = [str(t) for t in redact.get("terms") or [] if str(t).strip()]
            if not terms:
                terms = [t for t in dict.fromkeys([str(app["id"]), str(app.get("name") or "")]) if t.strip()]
            rules.append({"app": app["id"], "terms": terms, "label": str(redact.get("as") or DEFAULT_LABEL),
                          "lanes": [str(k) for k in redact.get("lanes") or []],
                          "allow": [str(w) for w in redact.get("allow") or []], "modules": own})
        return cls(site, apps, modules, pillar_ids, rules, source)

    @classmethod
    def load(cls, site: str, path: Path | None = None) -> "Visibility":
        """path: a merged pillars file (see pillars_doc); None reads applications.yaml and site_visibility.yaml."""
        return cls.from_pillars(pillars_doc(path), site, rules_source(path))

    # ---- text -----------------------------------------------------------------------------------------------

    @property
    def active(self) -> bool:
        return bool(self.rules)

    def _replace(self, match: re.Match) -> str:
        label = self._label[self._norm(match.group(0))]
        text, start, end = match.string, match.start(), match.end()
        if (start and text[start - 1] == "_") or (end < len(text) and text[end] == "_"):
            return label.replace(" ", "_")
        return label

    def redact(self, text: str) -> str:
        """text with every lane key, module ID and term of every hidden application replaced (see the module doc)."""
        if not self.rules or not isinstance(text, str) or not text:
            return text
        if self._lane_pattern:
            text = self._lane_pattern.sub(lambda m: self._lane_ids[m.group(0)], text)
        if self._module_pattern:
            text = self._module_pattern.sub(lambda m: self._label[self._norm(m.group(0))].replace(" ", "_"), text)
        if self._pattern:
            text = self._pattern.sub(self._replace, text)
        return text

    def redact_value(self, value):
        """A copy of a JSON-like value with every string (keys too) redacted. Two keys that redact to the same text are
        merged (lists joined, dicts merged); two different plain values under one key raise ValueError."""
        if not self.rules:
            return value
        if isinstance(value, str):
            return self.redact(value)
        if isinstance(value, list):
            return [self.redact_value(v) for v in value]
        if isinstance(value, dict):
            out = {}
            for k, v in value.items():
                key = self.redact(k) if isinstance(k, str) else k
                v = self.redact_value(v)
                out[key] = self._merge(out[key], v, key) if key in out else v
            return out
        return value

    def _merge(self, a, b, key):
        if isinstance(a, list) and isinstance(b, list):
            return a + b
        if isinstance(a, dict) and isinstance(b, dict):
            merged = dict(a)
            for k, v in b.items():
                merged[k] = self._merge(merged[k], v, k) if k in merged else v
            return merged
        if a == b:
            return a
        raise ValueError(f"redaction made two different values share the key {key!r}")

    def lane_label(self, role_key: str, default: str) -> str:
        """The name shown for a lane or role: the neutral label for a lane listed in `lanes`, else the redacted name."""
        if role_key in self._lanes:
            return self._lanes[role_key]
        return self.redact(default)

    def names_label(self, text: str) -> bool:
        """Whether text holds a neutral label (or its identifier form): it was redacted, for example a document path."""
        return any(label in text or label.replace(" ", "_") in text for label in self.labels)

    def find_terms(self, text: str) -> list:
        """The terms the redaction would replace in text (whole words), as written there."""
        if not self._pattern or not text:
            return []
        seen = {}
        for match in self._pattern.finditer(text):
            seen.setdefault(match.group(0).casefold(), match.group(0))
        return list(seen.values())

    def guard_hits(self, text: str) -> list:
        """The leak guard on one text: each term, module ID or lane key found anywhere in it (case-insensitive), except
        inside an allowlisted word or inside a longer term already found there."""
        hits = []
        if not text:
            return hits
        for terms, allow in self._guards:
            allowed = [m.span() for a in allow for m in a.finditer(text)]
            taken = []
            for term, pattern in terms:
                for m in pattern.finditer(text):
                    s, e = m.span()
                    if any(a <= s and e <= b for a, b in allowed + taken):
                        continue
                    taken.append((s, e))
                    if term not in hits:
                        hits.append(term)
        return hits

    # ---- files ----------------------------------------------------------------------------------------------

    def scan_file(self, path: Path, pdf_text: bool = False) -> list:
        """Leak-guard findings for one file (its content; the caller checks its path): terms, or a failure in brackets."""
        path = Path(path)
        suffix = path.suffix.lower()
        try:
            if suffix in TEXT_SUFFIXES:
                texts = decode_strict(path.read_bytes())
                if texts is None:
                    return ["(unreadable: not UTF-8 or UTF-16 text)"]
                return list(dict.fromkeys(h for t in texts for h in self.guard_hits(t)))
            if suffix in ZIP_SUFFIXES:
                found = []
                with zipfile.ZipFile(path) as archive:
                    for info in archive.infolist():
                        found += self.guard_hits(info.filename)
                        if info.is_dir() or Path(info.filename).suffix.lower() in ZIP_BINARY_OK:
                            continue
                        texts = decode_strict(archive.read(info))
                        if texts is None:
                            found.append(f"(unreadable part {info.filename})")
                            continue
                        found += [h for t in texts for h in self.guard_hits(t)]
                        if Path(info.filename).suffix.lower() in XML_PARTS:
                            # A term split across text runs (<w:t>Bee</w:t></w:r><w:r><w:t>Corp</w:t>) is only
                            # visible with the tags removed.
                            found += [h for t in texts for h in self.guard_hits(xml_text(t))]
                return list(dict.fromkeys(found))
            if suffix in NAME_ONLY:
                if pdf_text:
                    import pypdf
                    return list(dict.fromkeys(h for page in pypdf.PdfReader(str(path)).pages
                                              for h in self.guard_hits(page.extract_text() or "")))
                return []
            if suffix in BINARY_OK:
                return []
            return [f"(file type not checked: {suffix or 'no suffix'})"]
        except (OSError, zipfile.BadZipFile, ValueError) as exc:
            return [f"(unreadable: {exc})"]
        except Exception as exc:  # pypdf raises its own errors for damaged files
            return [f"(unreadable: {exc})"]

    def blocking_terms(self, path: Path) -> list:
        """What keeps a file off this site as it is: [] when it may be served. A text file that is redacted on the way out
        is judged by its name only. A preview image is judged by the BPMN it was drawn from (preview/X.png, bpmn/X.bpmn)."""
        if not self.rules:
            return []
        path = Path(path)
        found = self.guard_hits(path.name)
        suffix = path.suffix.lower()
        if suffix == ".png" and path.parent.name == "preview":
            bpmn = path.parent.parent / "bpmn" / (path.stem + ".bpmn")
            if bpmn.is_file():
                found += self.scan_file(bpmn)
        elif suffix not in REDACTED_SUFFIXES:
            found += self.scan_file(path, pdf_text=True)
        return list(dict.fromkeys(found))

    def publishable(self, path: Path) -> bool:
        """Whether the local viewer may serve a file as it is (it does not rewrite Office files)."""
        return not self.blocking_terms(path)

    def omit(self, shown: str, why) -> bool:
        """Record a download left out of this site (why: a reason, or the terms it names). Returns False."""
        self.omitted.append(f"{shown}: left out of the {self.site} site, " + (why if isinstance(why, str) else
                                                                                 f"it names {', '.join(why)}"))
        return False

    def copy_out(self, src: Path, target: Path, shown: str = "") -> bool:
        """Publish one download at target. With nothing hidden it is a plain copy. Otherwise: a redactable text file is
        written redacted (the build's guard judges what is left); an Office file is rewritten (redact_office) and left out
        only when it cannot be read or still leaks; a preview image is left out when its BPMN names a term; any other
        file (PDF, ArchiMate, zip) is left out when it names a term. Returns whether the file was published."""
        src, target = Path(src), Path(target)
        shown = shown or src.name
        target.parent.mkdir(parents=True, exist_ok=True)
        if not self.rules:
            shutil.copyfile(src, target)
            return True
        named = self.guard_hits(src.name)
        if named:
            return self.omit(shown, named)
        suffix = src.suffix.lower()
        if suffix in REDACTED_SUFFIXES:
            text, encoding = decode_text(src.read_bytes())
            if text is None:
                return self.omit(shown, "it is not readable text")
            target.write_bytes(self.redact(text).encode(encoding))
            return True
        if suffix in OFFICE_REDACT:
            problem = self.redact_office(src, target)
            left = [problem] if problem else self.scan_file(target)
            if left:
                target.unlink(missing_ok=True)
                return self.omit(shown, left if not problem else f"it could not be redacted ({problem})")
            return True
        found = self.blocking_terms(src)
        if found:
            return self.omit(shown, found)
        shutil.copyfile(src, target)
        return True

    def redact_office(self, src: Path, dst: Path) -> str:
        """Write a redacted copy of an Office file at dst. Workbooks (openpyxl): every text cell, sheet title, comment and
        document property is redacted, and on a sheet named Roles each row holding a hidden lane role key is removed.
        Word, PowerPoint and Visio files: the XML parts are redacted; text runs are not joined, so a term split across
        runs is left as it is and the guard (which also reads each part with its tags removed) then leaves the file out.
        Every XML part of the result must parse. Returns "" or what went wrong."""
        src, dst = Path(src), Path(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        handle, name = tempfile.mkstemp(suffix=src.suffix, dir=dst.parent)
        os.close(handle)
        tmp = Path(name)
        try:
            if src.suffix.lower() in (".xlsx", ".xlsm"):
                self._redact_workbook(src, tmp)
            else:
                self._redact_zip(src, tmp)
            with zipfile.ZipFile(tmp) as check:
                bad = check.testzip()
                if bad:
                    return f"damaged part {bad}"
                for info in check.infolist():
                    if Path(info.filename).suffix.lower() in XML_PARTS:
                        try:
                            ElementTree.fromstring(check.read(info))
                        except ElementTree.ParseError as exc:
                            return f"part {info.filename} is not valid XML after redaction ({exc})"
            tmp.replace(dst)
            return ""
        except Exception as exc:  # openpyxl and zipfile raise many kinds of errors for a damaged file
            return f"{type(exc).__name__}: {exc}"
        finally:
            tmp.unlink(missing_ok=True)

    def _redact_workbook(self, src: Path, dst: Path) -> None:
        import openpyxl
        book = openpyxl.load_workbook(src, keep_vba=src.suffix.lower() == ".xlsm")
        lanes = set(self._lanes)
        for sheet in book.worksheets:
            if sheet.title.strip().casefold() == "roles" and lanes:
                rows = [cells[0].row for cells in sheet.iter_rows()
                        if any(isinstance(c.value, str) and c.value.strip() in lanes for c in cells)]
                for row in reversed(rows):
                    sheet.delete_rows(row)
            for cells in sheet.iter_rows():
                for cell in cells:
                    if isinstance(cell.value, str):
                        cell.value = self.redact(cell.value)
                    if cell.comment is not None:
                        cell.comment.text = self.redact(cell.comment.text)
                    link = cell.hyperlink
                    if link is not None and self.guard_hits(" ".join(str(getattr(link, f, "") or "")
                                                                      for f in ("target", "location", "tooltip", "display"))):
                        cell.hyperlink = None   # a link to a document named for the hidden application: keep the text only
            title = self.redact(sheet.title)[:31]
            if title != sheet.title and title not in book.sheetnames:
                sheet.title = title
        props = book.properties
        for field in ("title", "subject", "creator", "keywords", "description", "category", "lastModifiedBy"):
            value = getattr(props, field, None)
            if isinstance(value, str):
                setattr(props, field, self.redact(value))
        book.save(dst)

    def _redact_zip(self, src: Path, dst: Path) -> None:
        with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                data = zin.read(info)
                if Path(info.filename).suffix.lower() in (".xml", ".rels", ".vml"):
                    try:
                        data = self.redact(data.decode("utf-8")).encode("utf-8")
                    except UnicodeDecodeError:
                        data = self.redact(data.decode("utf-16")).encode("utf-16")
                zout.writestr(info, data)

    def find_leaks(self, root: Path) -> list:
        """[(relative path, term or failure)] for every file under root that still names a hidden application, or that
        the guard cannot read (the leak guard). PDFs are checked by name only and listed in self.name_checked."""
        self.name_checked = []
        if not self.rules:
            return []
        root = Path(root)
        if root.is_file():
            files, base = [root], root.parent
        else:
            files, base = sorted(p for p in root.rglob("*") if p.is_file()), root
        leaks = []
        for path in files:
            rel = path.relative_to(base).as_posix()
            if path.suffix.lower() in NAME_ONLY:
                self.name_checked.append(rel)
            for term in dict.fromkeys(self.guard_hits(rel) + self.scan_file(path)):
                leaks.append((rel, term))
        return leaks

    def check_site(self, root: Path) -> list:
        """The leak guard as build problems: one line per file and term."""
        return [f"leak guard ({self.site}): {rel} names hidden application term {term!r}" if not term.startswith("(")
                else f"leak guard ({self.site}): {rel} {term[1:-1]}" for rel, term in self.find_leaks(root)]

    def redact_tree(self, root: Path, skip=("static",)) -> list:
        """Rewrite every redactable text file under root in place (the folders in skip hold the site's own scripts and
        styles, which the guard checks but which are never rewritten). A file that is not UTF-8 or UTF-16 is left for the
        guard to report. Returns the relative paths changed."""
        changed = []
        if not self.rules:
            return changed
        root = Path(root)
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            rel = path.relative_to(root)
            if rel.parts and rel.parts[0] in skip or path.suffix.lower() not in REDACTED_SUFFIXES:
                continue
            text, encoding = decode_text(path.read_bytes())
            if text is None:
                continue
            new = self.redact(text)
            if new != text:
                path.write_bytes(new.encode(encoding))   # written back in the encoding it was read in
                changed.append(rel.as_posix())
        return changed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("site_dir", type=Path, nargs="+", help="built site folders (dist/web, dist/web-lite, dist/rex-hub)")
    ap.add_argument("--site", choices=SITES, required=True)
    ap.add_argument("--pillars", type=Path, default=None,
                    help="a merged pillars file (applications with hidden_in and redact) instead of applications.yaml "
                         "and site_visibility.yaml")
    a = ap.parse_args(argv)
    vis = Visibility.load(a.site, a.pillars)
    if not vis.active:
        print(f"leak guard ({a.site}): no application is hidden on this site; nothing to check")
        return 0
    failed = 0
    for folder in a.site_dir:
        problems = vis.check_site(folder)
        for line in problems:
            print(line)
        failed += len(problems)
        print(f"leak guard ({a.site}): {len(problems)} leak(s) in {folder} for {', '.join(sorted(vis.hidden_apps))} "
              f"({len(vis.guard_terms)} terms); {len(vis.name_checked)} PDFs name-checked only")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
