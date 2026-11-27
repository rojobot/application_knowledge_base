// Tile navigation: application > pillar > module > business process tiles, then the process page (/#<id>).
// The path lives in the URL hash as ids joined by "/", e.g. #OFC/ERP/GLG.
const gridEl = document.getElementById("tile-grid");
const crumbsEl = document.getElementById("crumbs");
const scopeOnlyEl = document.getElementById("scope-only");
const l4OnlyEl = document.getElementById("l4-only");
let data = null;

scopeOnlyEl.checked = localStorage.getItem("scopeOnly") === "1";
scopeOnlyEl.addEventListener("change", () => {
  localStorage.setItem("scopeOnly", scopeOnlyEl.checked ? "1" : "0");
  render();
});
l4OnlyEl.checked = localStorage.getItem("l4Only") === "1";
l4OnlyEl.addEventListener("change", () => {
  localStorage.setItem("l4Only", l4OnlyEl.checked ? "1" : "0");
  render();
});
document.getElementById("reload").addEventListener("click", (event) => rexReload(event.currentTarget, (body) => {
  data = body;
  render();
}));
window.addEventListener("hashchange", render);

load();

async function load() {
  const res = await fetch("/api/tree");
  data = await res.json();
  render();
}

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function plural(n, word, many) {
  return `${n} ${n === 1 ? word : many || (word === "process" ? "processes" : word + "s")}`;
}

function keep(proc) {
  if (scopeOnlyEl.checked && !proc.in_scope) return false;
  if (l4OnlyEl.checked && !proc.has_map) return false;
  return true;
}

function moduleProcs(module) {
  return [...(module.overview || []), ...module.areas.flatMap((a) => a.processes)].filter(keep);
}

// Business processes of a module: its areas, plus the overview as a pseudo-area. Empty ones are dropped.
function moduleAreas(module) {
  const all = [{ id: "OVERVIEW", name: "Overview", processes: module.overview || [] }, ...module.areas];
  return all.map((a) => ({ ...a, processes: a.processes.filter(keep) })).filter((a) => a.processes.length);
}

function pillarProcs(pillar) {
  return pillar.modules.flatMap(moduleProcs);
}

function tile(title, id, meta, href, extra) {
  const a = el("a", "tile" + (extra ? " " + extra : ""));
  if (href) a.href = href;
  else a.setAttribute("aria-disabled", "true");
  a.append(el("span", "tile-id", id), el("span", "tile-name", title), el("span", "tile-meta", meta));
  return a;
}

function render() {
  if (!data) return;
  const path = decodeURIComponent(location.hash.slice(1)).split("/").filter(Boolean);
  const app = data.applications.find((a) => a.id === path[0]);
  const pillar = app && app.pillars.find((p) => p.id === path[1]);
  const module = pillar && pillar.modules.find((m) => m.id === path[2]);
  const areas = module ? moduleAreas(module) : [];
  const area = module && areas.find((a) => a.id === path[3]);
  const proc = area && area.processes.find((p) => p.id === path[4]);
  const trail = [app, pillar, module, area, proc].filter(Boolean);

  crumbsEl.replaceChildren();
  const home = el("a", "", "Applications");
  home.href = "#";
  crumbsEl.append(home);
  trail.forEach((node, i) => {
    crumbsEl.append(el("span", "sep", "/"));
    if (i === trail.length - 1) {
      const here = el("span", "", node.name);
      here.setAttribute("aria-current", "page");
      crumbsEl.append(here);
    } else {
      const a = el("a", "", node.name);
      a.href = "#" + path.slice(0, i + 1).map(encodeURIComponent).join("/");
      crumbsEl.append(a);
    }
  });

  gridEl.replaceChildren();
  gridEl.className = "tile-grid";
  const base = (n) => "#" + path.slice(0, n).map(encodeURIComponent).join("/") + (n ? "/" : "");
  if (!app) {
    for (const a of data.applications) {
      const mods = a.pillars.reduce((n, p) => n + p.modules.length, 0);
      const planned = a.status === "planned";
      gridEl.append(tile(a.name, a.id, planned ? "Planned, not yet cataloged" : `${plural(a.pillars.length, "pillar")}, ${plural(mods, "module")}`,
        planned ? "" : "#" + encodeURIComponent(a.id), planned ? "planned" : ""));
    }
  } else if (!pillar) {
    if (!app.pillars.length) gridEl.append(el("p", "empty", app.note || "Nothing cataloged yet."));
    for (const p of app.pillars) {
      gridEl.append(tile(p.name, p.id, `${plural(p.modules.length, "module")}, ${plural(pillarProcs(p).length, "process")}`,
        base(1) + encodeURIComponent(p.id)));
    }
  } else if (!module) {
    for (const m of pillar.modules) {
      gridEl.append(tile(m.name, m.id, plural(moduleAreas(m).length, "business process", "business processes"), base(2) + encodeURIComponent(m.id)));
    }
  } else if (!area) {
    if (!areas.length) gridEl.append(el("p", "empty", "No business processes match the current filters."));
    for (const a of areas) {
      gridEl.append(tile(a.name, a.id, plural(a.processes.length, "process"), base(3) + encodeURIComponent(a.id)));
    }
  } else if (!proc) {
    for (const proc of area.processes) {
      const meta = [proc.status, proc.has_map ? "map" : "", proc.question_count ? `${proc.answered_count}/${proc.question_count} answered` : ""]
        .filter(Boolean).join(" · ");
      gridEl.append(tile(proc.name, proc.id, meta, base(4) + encodeURIComponent(proc.id), proc.in_scope ? "in-scope" : ""));
    }
  } else {
    // The process page runs in a frame so the breadcrumb stays available.
    const frame = el("iframe", "process-frame");
    frame.title = proc.name;
    frame.src = "/?embed=1#" + encodeURIComponent(proc.id);
    gridEl.className = "";
    gridEl.append(frame);
  }
  document.title = "REX: " + (trail.length ? trail[trail.length - 1].name : "Browse by tiles");
}
