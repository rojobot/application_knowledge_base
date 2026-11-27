// Test scripts page: application, pillar, module, business process, test script.
// The hash is a process ID (all its scripts) or a test script ID (that script only).
const treeEl = document.getElementById("tree");
const detailEl = document.getElementById("detail");
const searchEl = document.getElementById("search");
const openIds = new Set();
let data = null;
let selected = "";
let primed = false;
let viewMode = rexView.get();
const layoutEl = document.querySelector(".layout");
const tileView = document.createElement("main");
tileView.className = "role-page";
tileView.hidden = true;
const crumbsEl = document.createElement("nav");
crumbsEl.className = "crumbs";
crumbsEl.setAttribute("aria-label", "Breadcrumb");
const gridEl = document.createElement("div");
gridEl.className = "tile-grid";
const tileDetail = document.createElement("div");
tileView.append(crumbsEl, gridEl, tileDetail);
layoutEl.after(tileView);
window.addEventListener("rexview", (event) => { viewMode = event.detail; applyView(); });

searchEl.addEventListener("input", () => { renderTree(); if (viewMode === "tiles") applyView(); });
document.getElementById("reload").addEventListener("click", reload);
document.getElementById("expand-all").addEventListener("click", () => {
  expandAll();
  renderTree();
});
document.getElementById("collapse-all").addEventListener("click", () => {
  openIds.clear();
  renderTree();
});
window.addEventListener("hashchange", () => {
  if (viewMode === "tiles") { applyView(); return; }
  const id = decodeURIComponent(location.hash.slice(1));
  if (id && id !== selected) openItem(id);
});

load();

async function load() {
  const res = await fetch("/api/tests");
  data = await res.json();
  if (!primed) {
    data.applications.forEach((app) => openIds.add(key("app", app.id)));
    primed = true;
  }
  renderTree();
  if (viewMode === "tiles") { applyView(); return; }
  const id = decodeURIComponent(location.hash.slice(1));
  if (id) openItem(id);
}

function reload() {
  return rexReload(document.getElementById("reload"), () => load());
}

function key(...parts) {
  return parts.join(":");
}

function query() {
  return searchEl.value.trim().toLowerCase();
}

function hay(node) {
  return `${node.id || ""} ${node.name || ""}`.toLowerCase();
}

function visibleModule(module, q) {
  if (!q || hay(module).includes(q)) return module;
  const processes = [];
  for (const proc of module.processes) {
    if (hay(proc).includes(q)) {
      processes.push(proc);
      continue;
    }
    const scripts = proc.scripts.filter((s) => hay(s).includes(q));
    if (scripts.length) processes.push({ ...proc, scripts });
  }
  return processes.length ? { ...module, processes } : null;
}

function scriptCount(modules) {
  return modules.reduce((n, m) => n + m.processes.reduce((k, p) => k + p.scripts.length, 0), 0);
}

function plural(n, word) {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}

function renderTree() {
  treeEl.replaceChildren();
  if (!data) return;
  const q = query();
  for (const app of data.applications) {
    const pillars = [];
    for (const pillar of app.pillars) {
      const modules = pillar.modules.map((m) => visibleModule(m, q)).filter(Boolean);
      if (q && !modules.length && !hay(pillar).includes(q)) continue;
      pillars.push({ pillar, modules: modules.length ? modules : pillar.modules });
    }
    if (q && !pillars.length && !hay(app).includes(q)) continue;
    treeEl.append(appView(app, pillars, Boolean(q)));
  }
  if (data.errors && data.errors.length) {
    const note = document.createElement("p");
    note.className = "error";
    note.textContent = data.errors.join(" ");
    treeEl.append(note);
  }
}

function appView(app, pillars, forceOpen) {
  const wrap = document.createElement("section");
  wrap.className = "app";
  const k = key("app", app.id);
  const open = forceOpen || openIds.has(k);
  const count = pillars.reduce((n, { modules }) => n + scriptCount(modules), 0);
  const meta = app.pillars.length ? plural(count, "script") : (app.status === "planned" ? "Planned" : "No scripts");
  wrap.append(branchButton(app.name, k, "application", meta, open));
  if (!open) return wrap;
  if (!app.pillars.length) {
    const note = document.createElement("p");
    note.className = "placeholder";
    note.textContent = app.status === "planned"
      ? "No test scripts yet. Scripts appear here once this application's catalogs have L4 flows and generated scripts."
      : "No test scripts yet.";
    wrap.append(note);
    return wrap;
  }
  pillars.forEach(({ pillar, modules }) => wrap.append(pillarView(pillar, modules, forceOpen)));
  return wrap;
}

function pillarView(pillar, modules, forceOpen) {
  const wrap = document.createElement("section");
  wrap.className = "group";
  const k = key("pillar", pillar.id);
  const open = forceOpen || openIds.has(k);
  wrap.append(branchButton(pillar.name, k, "pillar", plural(scriptCount(modules), "script"), open));
  if (open) modules.forEach((m) => wrap.append(moduleView(m, forceOpen)));
  return wrap;
}

function moduleView(module, forceOpen) {
  const wrap = document.createElement("div");
  wrap.className = "module";
  const k = key("module", module.id);
  const open = forceOpen || openIds.has(k);
  wrap.append(branchButton(`${module.id} ${module.name}`, k, "module", `${scriptCount([module])}`, open));
  if (open) module.processes.forEach((p) => wrap.append(processView(p, forceOpen)));
  return wrap;
}

function processView(proc, forceOpen) {
  const wrap = document.createElement("div");
  wrap.className = "area";
  const k = key("proc", proc.id);
  const open = forceOpen || openIds.has(k);
  const btn = branchButton(`${proc.id} ${proc.name}`, k, "area", `${proc.scripts.length}`, open);
  if (proc.id === selected) btn.setAttribute("aria-current", "true");
  btn.addEventListener("click", () => go(proc.id));
  wrap.append(btn);
  if (!open) return wrap;
  const list = document.createElement("ul");
  list.className = "processes";
  proc.scripts.forEach((s) => {
    const item = document.createElement("li");
    const b = document.createElement("button");
    b.type = "button";
    b.className = "node process";
    if (s.id === selected) b.setAttribute("aria-current", "true");
    const id = document.createElement("span");
    id.className = "id";
    id.textContent = s.id;
    const name = document.createElement("span");
    name.className = "name";
    name.textContent = s.name;
    const meta = document.createElement("span");
    meta.className = "meta";
    meta.textContent = `${s.status} · ${plural(s.steps, "step")}`;
    b.append(id, name, meta);
    b.addEventListener("click", () => go(s.id));
    item.append(b);
    list.append(item);
  });
  wrap.append(list);
  return wrap;
}

function expandAll() {
  if (!data) return;
  for (const app of data.applications) {
    openIds.add(key("app", app.id));
    for (const pillar of app.pillars) {
      openIds.add(key("pillar", pillar.id));
      for (const module of pillar.modules) {
        openIds.add(key("module", module.id));
        module.processes.forEach((proc) => openIds.add(key("proc", proc.id)));
      }
    }
  }
}

function go(id) {
  const next = encodeURIComponent(id);
  if (location.hash === "#" + next) openItem(id);
  else location.hash = next;
}

function branchButton(label, k, kind, count, open) {
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "node " + kind;
  btn.setAttribute("aria-expanded", open ? "true" : "false");
  const caret = document.createElement("span");
  caret.setAttribute("aria-hidden", "true");
  caret.textContent = open ? "▾" : "▸";
  const name = document.createElement("span");
  name.className = "name";
  name.textContent = label;
  btn.append(caret, name);
  if (count) {
    const meta = document.createElement("span");
    meta.className = "meta";
    meta.textContent = count;
    btn.append(meta);
  }
  btn.addEventListener("click", () => {
    if (openIds.has(k)) openIds.delete(k);
    else openIds.add(k);
    renderTree();
  });
  return btn;
}

// Find the process for an ID that is either a process or one of its scripts, and open the tree down to it.
function locate(id) {
  if (!data) return null;
  for (const app of data.applications) {
    for (const pillar of app.pillars) {
      for (const module of pillar.modules) {
        for (const proc of module.processes) {
          if (proc.id === id || proc.scripts.some((s) => s.id === id)) {
            [key("app", app.id), key("pillar", pillar.id), key("module", module.id), key("proc", proc.id)]
              .forEach((k) => openIds.add(k));
            return proc.id;
          }
        }
      }
    }
  }
  return null;
}

async function openItem(id) {
  selected = id;
  const procId = locate(id);
  renderTree();
  if (!procId) {
    detailEl.replaceChildren(message("No test scripts are recorded for that ID."));
    return;
  }
  detailEl.replaceChildren(message("Loading the test scripts…"));
  const res = await fetch("/api/process/" + encodeURIComponent(procId));
  if (!res.ok) {
    detailEl.replaceChildren(message("That process is not in the catalog."));
    return;
  }
  const proc = await res.json();
  if (selected !== id) return;
  renderDetail(proc, id === procId ? "" : id);
}

function renderDetail(proc, scriptId) {
  detailEl.replaceChildren();
  const crumb = document.createElement("p");
  crumb.className = "crumb";
  crumb.textContent = [proc.application, proc.pillar, `${proc.module_id} ${proc.module_name}`, proc.area_name]
    .filter(Boolean).join(" / ");
  const title = document.createElement("h2");
  title.textContent = proc.name;
  const facts = document.createElement("ul");
  facts.className = "facts";
  [proc.id, proc.status, proc.role].filter(Boolean).forEach((text) => {
    const li = document.createElement("li");
    li.textContent = text;
    facts.append(li);
  });
  const back = document.createElement("p");
  const link = document.createElement("a");
  link.href = "/#" + encodeURIComponent(proc.id);
  link.textContent = "Open this process (map and questions)";
  back.append(link);
  detailEl.append(crumb, title, facts, back);
  const scripts = (proc.test_scripts || []).filter((s) => !scriptId || s.id === scriptId);
  const head = document.createElement("h3");
  head.textContent = scriptId ? "Test script" : `Test scripts (${scripts.length})`;
  const note = document.createElement("p");
  note.className = "ts-note";
  note.textContent = "Draft scripts generated from the L4 flow. The Navigation column shows the menu path when the guide states one. Expected results restate the guide; navigation rows are Unverified until checked in a live environment.";
  detailEl.append(head, note);
  scripts.forEach((s, i) => detailEl.append(testScriptCard(s, Boolean(scriptId) || i === 0, proc.steps)));
}

function message(text) {
  const p = document.createElement("p");
  p.className = "empty";
  p.textContent = text;
  return p;
}


// ---- Tiles ----
// Application, pillar, module and business process tiles; a process tile opens its test scripts. The path is kept in the
// hash (#app/pillar/module/process), so it can be bookmarked.
function tileEl(kicker, title, meta, href, extra) {
  const a = document.createElement(href ? "a" : "div");
  a.className = "tile" + (extra ? " " + extra : "");
  if (href) a.href = href;
  for (const [cls, value] of [["tile-id", kicker], ["tile-name", title], ["tile-meta", meta]]) {
    const span = document.createElement("span");
    span.className = cls;
    span.textContent = value;
    a.append(span);
  }
  return a;
}

function textMatches(node, q) {
  if (!q || hay(node).includes(q)) return true;
  const kids = node.pillars || node.modules || node.processes || node.scripts || [];
  return kids.some((kid) => textMatches(kid, q));
}

function applyView() {
  const tiles = viewMode === "tiles";
  layoutEl.hidden = tiles;
  tileView.hidden = !tiles;
  document.getElementById("expand-all").hidden = tiles;
  document.getElementById("collapse-all").hidden = tiles;
  if (!tiles) {
    layoutEl.append(detailEl);
    let id = decodeURIComponent(location.hash.slice(1));
    // A tile address (#app/pillar/module/process) becomes the process ID the list uses.
    if (id.includes("/")) {
      id = id.split("/").filter(Boolean)[3] || "";
      history.replaceState(null, "", id ? "#" + encodeURIComponent(id) : location.pathname);
    }
    if (id) openItem(id);
    return;
  }
  if (!data) return;
  // A process or script ID (the list's hash) becomes a tile address.
  const current = decodeURIComponent(location.hash.slice(1));
  if (current && !current.includes("/")) {
    for (const app of data.applications) for (const pillar of app.pillars) for (const module of pillar.modules) {
      for (const proc of module.processes) {
        if (proc.id === current || proc.scripts.some((s) => s.id === current)) {
          history.replaceState(null, "", "#" + [app.id, pillar.id, module.id, proc.id].map(encodeURIComponent).join("/"));
        }
      }
    }
  }
  renderTiles();
}

function renderTiles() {
  const q = query();
  const path = decodeURIComponent(location.hash.slice(1)).split("/").filter(Boolean);
  const app = data.applications.find((a) => a.id === path[0]);
  const pillar = app && app.pillars.find((p) => p.id === path[1]);
  const module = pillar && pillar.modules.find((m) => m.id === path[2]);
  const proc = module && module.processes.find((p) => p.id === path[3]);
  const trail = [app, pillar, module, proc].filter(Boolean);

  crumbsEl.replaceChildren();
  const home = document.createElement("a");
  home.textContent = "Applications";
  home.href = "#";
  crumbsEl.append(home);
  trail.forEach((node, i) => {
    const sep = document.createElement("span");
    sep.className = "sep";
    sep.textContent = "/";
    crumbsEl.append(sep);
    const label = node.name;
    if (i === trail.length - 1) {
      const here = document.createElement("span");
      here.textContent = label;
      here.setAttribute("aria-current", "page");
      crumbsEl.append(here);
    } else {
      const a = document.createElement("a");
      a.textContent = label;
      a.href = "#" + path.slice(0, i + 1).map(encodeURIComponent).join("/");
      crumbsEl.append(a);
    }
  });

  gridEl.replaceChildren();
  tileDetail.replaceChildren();
  const base = (n) => "#" + path.slice(0, n).map(encodeURIComponent).join("/") + (n ? "/" : "");
  if (proc) {
    gridEl.hidden = true;
    tileDetail.append(detailEl);
    openItem(proc.id);
    return;
  }
  gridEl.hidden = false;
  if (!app) {
    for (const a of data.applications.filter((x) => textMatches(x, q))) {
      const count = a.pillars.reduce((n, p) => n + scriptCount(p.modules), 0);
      const planned = !a.pillars.length;
      gridEl.append(tileEl(a.id, a.name, planned ? "Planned, no test scripts yet" : plural(count, "script"),
        planned ? "" : "#" + encodeURIComponent(a.id), planned ? "planned" : ""));
    }
  } else if (!pillar) {
    for (const p of app.pillars.filter((x) => textMatches(x, q))) {
      gridEl.append(tileEl(p.id, p.name, plural(scriptCount(p.modules), "script"), base(1) + encodeURIComponent(p.id)));
    }
  } else if (!module) {
    for (const m of pillar.modules.filter((x) => textMatches(x, q))) {
      gridEl.append(tileEl(m.id, m.name, plural(scriptCount([m]), "script"), base(2) + encodeURIComponent(m.id)));
    }
  } else {
    for (const p of module.processes.filter((x) => textMatches(x, q))) {
      gridEl.append(tileEl(p.id, p.name, plural(p.scripts.length, "script"), base(3) + encodeURIComponent(p.id)));
    }
  }
  if (!gridEl.childNodes.length) {
    const none = document.createElement("p");
    none.className = "empty";
    none.textContent = "Nothing matches.";
    gridEl.append(none);
  }
}
