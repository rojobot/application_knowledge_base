const treeEl = document.getElementById("role-tree");
const searchEl = document.getElementById("search");
const scopeOnlyEl = document.getElementById("scope-only");
const l4OnlyEl = document.getElementById("l4-only");
const openIds = new Set();
let data = null;
let primed = false;

scopeOnlyEl.checked = localStorage.getItem("scopeOnly") === "1";
scopeOnlyEl.addEventListener("change", () => {
  localStorage.setItem("scopeOnly", scopeOnlyEl.checked ? "1" : "0");
  renderTree();
});
l4OnlyEl.checked = localStorage.getItem("l4Only") === "1";
l4OnlyEl.addEventListener("change", () => {
  localStorage.setItem("l4Only", l4OnlyEl.checked ? "1" : "0");
  renderTree();
});
const tilesEl = document.getElementById("role-tiles");
const detailEl = document.getElementById("role-detail");
const crumbsEl = document.getElementById("crumbs");
const expandEl = document.getElementById("expand-all");
const collapseEl = document.getElementById("collapse-all");
let viewMode = rexView.get();
window.addEventListener("rexview", (event) => { viewMode = event.detail; renderTree(); });
window.addEventListener("hashchange", () => { if (viewMode === "tiles") renderTree(); });
searchEl.addEventListener("input", () => renderTree());
document.getElementById("reload").addEventListener("click", reload);
document.getElementById("expand-all").addEventListener("click", () => {
  expandAll();
  renderTree();
});
document.getElementById("collapse-all").addEventListener("click", () => {
  openIds.clear();
  renderTree();
});
load();

async function load() {
  const res = await fetch("/api/roles");
  data = await res.json();
  if (!primed) {
    data.applications.forEach((app) => openIds.add(id("app", app.id)));
    primed = true;
  }
  renderTree();
}

function reload() {
  return rexReload(document.getElementById("reload"), async () => {
    primed = false;
    openIds.clear();
    await load();
  });
}

function countLabel(n, word) {
  const plural = word === "process" ? "processes" : word + "s";
  return `${n} ${n === 1 ? word : plural}`;
}

function id(...parts) {
  return parts.join(":");
}

function query() {
  return searchEl.value.trim().toLowerCase();
}

function hay(node) {
  return `${node.id || ""} ${node.name || ""} ${node.key || ""}`.toLowerCase();
}

function rolesForApp(app) {
  const byKey = new Map();
  for (const pillar of app.pillars) {
    for (const module of pillar.modules) {
      for (const role of module.roles) {
        let entry = byKey.get(role.key);
        if (!entry) {
          entry = {
            key: role.key,
            name: role.name,
            predefined: role.predefined,
            custom: role.custom,
            sops: [],
            scripts: [],
            processes: [],
          };
          byKey.set(role.key, entry);
        } else {
          entry.predefined = entry.predefined || role.predefined;
          entry.custom = entry.custom || role.custom;
        }
        for (const sop of role.sops || []) entry.sops.push(sop);
        for (const proc of role.processes) {
          entry.processes.push({
            id: proc.id,
            name: proc.name,
            pillar: pillar.name,
            in_scope: proc.in_scope,
            has_map: proc.has_map,
            moduleId: module.id,
            moduleName: module.name,
          });
          for (const script of proc.scripts || []) entry.scripts.push(script);
        }
      }
    }
  }
  const roles = [...byKey.values()];
  for (const role of roles) {
    const seen = new Set();
    role.processes = role.processes.filter((proc) => {
      if (seen.has(proc.id)) return false;
      seen.add(proc.id);
      return true;
    });
    role.processes.sort((a, b) => a.id.localeCompare(b.id, undefined, { numeric: true }));
    const processIds = new Set(role.processes.map((proc) => proc.id));
    const moduleIds = new Set(role.processes.map((proc) => proc.moduleId));
    role.sops = role.sops.filter((sop) => moduleIds.has(sop.module_id));
    role.scripts = role.scripts.filter((script) => processIds.has(script.process_id));
  }
  roles.sort((a, b) => a.name.localeCompare(b.name) || a.key.localeCompare(b.key));
  return roles;
}

function processHay(proc) {
  return `${proc.id} ${proc.name} ${proc.pillar} ${proc.moduleId} ${proc.moduleName}`.toLowerCase();
}

function withProcesses(role, processes) {
  const processIds = new Set(processes.map((proc) => proc.id));
  const moduleIds = new Set(processes.map((proc) => proc.moduleId));
  return {
    ...role,
    processes,
    sops: (role.sops || []).filter((sop) => moduleIds.has(sop.module_id)),
    scripts: (role.scripts || []).filter((script) => processIds.has(script.process_id)),
  };
}

function listedRoles(roles) {
  return roles.flatMap((role) => {
    let processes = role.processes;
    if (scopeOnlyEl.checked) processes = processes.filter((proc) => proc.in_scope);
    if (l4OnlyEl.checked) processes = processes.filter((proc) => proc.has_map);
    return processes.length ? [withProcesses(role, processes)] : [];
  });
}

function visibleRoles(app, q) {
  const roles = listedRoles(rolesForApp(app));
  if (!q || hay(app).includes(q)) return roles;
  const out = [];
  for (const role of roles) {
    if (hay(role).includes(q)) {
      out.push(role);
      continue;
    }
    const processes = role.processes.filter((proc) => processHay(proc).includes(q));
    if (processes.length) out.push(withProcesses(role, processes));
  }
  return out;
}

function renderTree() {
  const tiles = viewMode === "tiles";
  treeEl.hidden = tiles;
  tilesEl.hidden = !tiles;
  detailEl.hidden = !tiles;
  crumbsEl.hidden = !tiles;
  expandEl.hidden = tiles;
  collapseEl.hidden = tiles;
  if (tiles) renderTiles();
  else renderList();
}

// Tile view: applications, then the roles of one application, then one role's procedures, scripts and processes.
// The path is kept in the URL hash (#<application>/<role key>), so it can be bookmarked and is saved with the reader's activity.
function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function tile(title, kicker, meta, href, extra) {
  const a = el("a", "tile" + (extra ? " " + extra : ""));
  if (href) a.href = href;
  else a.setAttribute("aria-disabled", "true");
  a.append(el("span", "tile-id", kicker), el("span", "tile-name", title), el("span", "tile-meta", meta));
  return a;
}

function renderTiles() {
  tilesEl.replaceChildren();
  detailEl.replaceChildren();
  crumbsEl.replaceChildren();
  if (!data) return;
  const q = query();
  const path = decodeURIComponent(location.hash.slice(1)).split("/").filter(Boolean);
  const app = data.applications.find((a) => a.id === path[0]);
  const roles = app ? visibleRoles(app, q) : [];
  const role = app && roles.find((r) => r.key === path.slice(1).join("/"));
  const trail = [app, role].filter(Boolean);

  const home = el("a", "", "Applications");
  home.href = "#";
  crumbsEl.append(home);
  trail.forEach((node, i) => {
    crumbsEl.append(el("span", "sep", "/"));
    const label = node.name;
    if (i === trail.length - 1) {
      const here = el("span", "", label);
      here.setAttribute("aria-current", "page");
      crumbsEl.append(here);
    } else {
      const a = el("a", "", label);
      a.href = "#" + encodeURIComponent(app.id);
      crumbsEl.append(a);
    }
  });

  if (role) {
    tilesEl.hidden = true;
    detailEl.append(roleBody(role));
  } else if (app) {
    if (!app.pillars.length) tilesEl.append(el("p", "empty", app.note || "Its roles appear here once its first catalog is registered."));
    else if (!roles.length) tilesEl.append(el("p", "empty", "No roles match the current filters."));
    for (const r of roles) {
      const kind = r.predefined ? "Oracle predefined" : (r.custom ? "Custom" : "Role");
      const meta = `${countLabel(r.processes.length, "process")}` +
        (r.sops.length ? `, ${countLabel(r.sops.length, "procedure")}` : "") +
        (r.scripts.length ? `, ${countLabel(r.scripts.length, "test script")}` : "");
      tilesEl.append(tile(r.name, kind, meta, "#" + encodeURIComponent(app.id) + "/" + encodeURIComponent(r.key)));
    }
  } else {
    const apps = data.applications.filter((a) => !(scopeOnlyEl.checked || l4OnlyEl.checked || q) || visibleRoles(a, q).length);
    if (!apps.length) tilesEl.append(el("p", "empty", "No applications match the current filters."));
    for (const a of apps) {
      const planned = !a.pillars.length;
      tilesEl.append(tile(a.name, a.id, planned ? "Planned, not yet cataloged" : countLabel(visibleRoles(a, q).length, "role"),
        planned ? "" : "#" + encodeURIComponent(a.id), planned ? "planned" : ""));
    }
  }
}

function renderList() {
  treeEl.replaceChildren();
  if (!data) return;
  const q = query();
  for (const app of data.applications) {
    const roles = visibleRoles(app, q);
    if ((scopeOnlyEl.checked || l4OnlyEl.checked) && app.pillars.length && !roles.length) continue;
    if (q && !roles.length && !hay(app).includes(q)) continue;
    treeEl.append(appView(app, roles, Boolean(q)));
  }
  if (data.errors && data.errors.length) {
    const note = document.createElement("p");
    note.className = "error";
    note.textContent = data.errors.join(" ");
    treeEl.append(note);
  }
}

function appView(app, roles, forceOpen) {
  const wrap = document.createElement("section");
  wrap.className = "app";
  const key = id("app", app.id);
  const open = forceOpen || openIds.has(key);
  wrap.append(branchButton(app.name, key, "application", app.pillars.length ? countLabel(roles.length, "role") : "Planned", open));
  if (!open) return wrap;
  if (!app.pillars.length) {
    const note = document.createElement("p");
    note.className = "placeholder";
    note.textContent = (app.note ? app.note + " " : "") +
      "Its roles appear here once its first catalog is registered.";
    wrap.append(note);
    return wrap;
  }
  roles.forEach((role) => wrap.append(roleView(app, role, forceOpen)));
  return wrap;
}

function roleView(app, role, forceOpen) {
  const wrap = document.createElement("section");
  wrap.className = "group";
  const key = id("role", app.id, role.key);
  const open = forceOpen || openIds.has(key);
  const kind = role.predefined ? "Oracle predefined" : (role.custom ? "Custom" : "");
  const label = kind ? `${role.name} (${kind})` : role.name;
  wrap.append(branchButton(label, key, "area", countLabel(role.processes.length, "process"), open));
  if (open) wrap.append(roleBody(role));
  return wrap;
}

function roleBody(role) {
  const wrap = document.createElement("div");
  wrap.append(roleBlock("Standard operating procedures", role.sops, "No standard operating procedures yet.", (sop) => {
    const link = document.createElement("a");
    link.className = "role-link";
    link.href = sop.path;
    link.textContent = sop.name;
    return link;
  }));
  wrap.append(roleBlock("Test scripts", role.scripts, "No test scripts yet.", (script) => {
    const link = document.createElement("a");
    link.className = "role-link";
    link.href = "/tests#" + encodeURIComponent(script.process_id);
    link.textContent = script.id + " " + script.name;
    return link;
  }));
  const heading = document.createElement("h3");
  heading.className = "role-block";
  heading.textContent = "Business processes";
  wrap.append(heading, processTable(role.processes));
  return wrap;
}

function roleBlock(title, items, empty, renderItem) {
  const wrap = document.createElement("div");
  const heading = document.createElement("h3");
  heading.className = "role-block";
  heading.textContent = title;
  wrap.append(heading);
  if (!items.length) {
    const note = document.createElement("p");
    note.className = "role-empty";
    note.textContent = empty;
    wrap.append(note);
    return wrap;
  }
  const list = document.createElement("ul");
  list.className = "role-list";
  items.forEach((item) => {
    const row = document.createElement("li");
    row.append(renderItem(item));
    list.append(row);
  });
  wrap.append(list);
  return wrap;
}

function processTable(processes) {
  const wrap = document.createElement("div");
  wrap.className = "role-table-wrap";
  const table = document.createElement("table");
  table.className = "role-processes";
  const cols = document.createElement("colgroup");
  const idCol = document.createElement("col");
  idCol.className = "process-id";
  const descriptionCol = document.createElement("col");
  const pillarCol = document.createElement("col");
  pillarCol.className = "pillar";
  cols.append(idCol, descriptionCol, pillarCol);
  const head = document.createElement("thead");
  const headRow = document.createElement("tr");
  for (const label of ["Process ID", "Description", "Pillar"]) {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = label;
    headRow.append(cell);
  }
  head.append(headRow);
  const body = document.createElement("tbody");
  processes.forEach((proc) => {
    const row = document.createElement("tr");
    const code = document.createElement("td");
    code.className = "process-id";
    const link = document.createElement("a");
    link.className = "role-link";
    link.href = "/#" + encodeURIComponent(proc.id);
    link.textContent = proc.id;
    code.append(link);
    const description = document.createElement("td");
    description.textContent = proc.name;
    const pillar = document.createElement("td");
    pillar.className = "pillar";
    pillar.textContent = proc.pillar;
    row.append(code, description, pillar);
    body.append(row);
  });
  table.append(cols, head, body);
  wrap.append(table);
  return wrap;
}

function expandAll() {
  if (!data) return;
  for (const app of data.applications) {
    openIds.add(id("app", app.id));
    rolesForApp(app).forEach((role) => openIds.add(id("role", app.id, role.key)));
  }
}

function branchButton(label, key, kind, count, open) {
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
    if (openIds.has(key)) openIds.delete(key);
    else openIds.add(key);
    renderTree();
  });
  return btn;
}
