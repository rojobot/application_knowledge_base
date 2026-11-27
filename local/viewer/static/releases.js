// Release register (ITIL-03). Reads /api/releases. Does not assign scope numbers.
// List shows the whole register on one page. Tiles shows one tile per production version, release and group of
// unassigned processes; a tile opens that item (#release-1, #unassigned-2).

const detail = document.getElementById("detail");
let register = null;
let viewMode = rexView.get();

document.getElementById("reload").addEventListener("click", (event) => rexReload(event.currentTarget, () => load()));
window.addEventListener("rexview", (event) => { viewMode = event.detail; if (register) render(register); });
window.addEventListener("hashchange", () => { if (register && viewMode === "tiles") render(register); });

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

function load() {
  detail.replaceChildren(el("p", "Loading the release register.", "empty"));
  fetch("/api/releases")
    .then((res) => res.json())
    .then((data) => { register = data; render(data); })
    .catch(() => {
      detail.replaceChildren(el("p", "The release register could not be loaded.", "error"));
    });
}

function intro(data) {
  const note = el("p", "", "notes");
  const assigned = data.scope_line_count
    ? `${data.scope_line_count} scope line${data.scope_line_count === 1 ? "" : "s"} are in the register. `
    : "No scope number has been assigned. ";
  note.textContent = "A release is one or more scope lines: application, pillar, module, vendor release, and a scope number. "
    + assigned
    + "An in-scope process that is not on a scope line is unassigned, not in production. "
    + "The exit criteria are still proposed.";
  return note;
}

function productionState(row) {
  return row.state === "unset" ? "unset" : row.release.join(", ");
}

function releaseCard(release, index) {
  const card = document.createElement("section");
  card.append(el("h4", `Release ${index + 1}`));
  if ((release.production_for || []).length) {
    card.append(el("p", `Production version for ${release.production_for.join(", ")}`, "notes"));
  }
  const table = document.createElement("table");
  table.className = "ts-steps";
  const head = document.createElement("tr");
  ["Scope line", "State", "Processes"].forEach((label) => head.append(el("th", label)));
  const thead = document.createElement("thead");
  thead.append(head);
  const body = document.createElement("tbody");
  release.lines.forEach((line) => {
    const tr = document.createElement("tr");
    tr.append(el("td", line.id));
    tr.append(el("td", line.state || ""));
    const processes = document.createElement("td");
    const ids = (line.processes || []).join(", ");
    processes.textContent = ids || "No processes on this line.";
    if ((line.steps || []).length) {
      processes.append(el("div", `${line.steps.length} in-scope steps`, "ts-small"));
    }
    tr.append(processes);
    body.append(tr);
  });
  table.append(thead, body);
  card.append(table);
  return card;
}

function groupBlock(group, open) {
  const block = document.createElement("details");
  block.open = Boolean(open);
  const summary = document.createElement("summary");
  const where = [group.application_name, group.pillar_name, group.module].filter(Boolean).join(" / ");
  summary.textContent = `${where} (${group.processes.length})`;
  block.append(summary);
  const list = document.createElement("ul");
  group.processes.forEach((proc) => {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = "/#" + encodeURIComponent(proc.id);
    link.textContent = proc.id;
    item.append(link);
    if (proc.name) item.append(document.createTextNode(" " + proc.name));
    list.append(item);
  });
  block.append(list);
  return block;
}

function render(data) {
  if (viewMode === "tiles") renderTiles(data);
  else renderList(data);
}

function renderList(data) {
  detail.replaceChildren();
  detail.append(el("h2", "Release register"), intro(data));
  (data.errors || []).forEach((message) => detail.append(el("p", message, "error")));

  detail.append(el("h3", "Production version"));
  const prod = document.createElement("ul");
  (data.production || []).forEach((row) => prod.append(el("li", `${row.name}: ${productionState(row)}`)));
  detail.append(prod);

  detail.append(el("h3", data.scope_line_count ? `Scope lines (${data.scope_line_count})` : "Scope lines"));
  if (!(data.releases || []).length) {
    detail.append(el("p", "No scope lines yet.", "empty"));
  } else {
    data.releases.forEach((release, index) => detail.append(releaseCard(release, index)));
  }

  const count = data.unassigned_count || 0;
  detail.append(el("h3", `Unassigned in-scope processes (${count})`));
  if (!count) {
    detail.append(el("p", "Every in-scope process is on a scope line, or none are in scope.", "empty"));
  } else {
    (data.unassigned || []).forEach((group) => detail.append(groupBlock(group, false)));
  }
}

function tile(kicker, title, meta, href) {
  const a = el(href ? "a" : "div", "", "tile");
  if (href) a.href = href;
  a.append(el("span", kicker, "tile-id"), el("span", title, "tile-name"), el("span", meta, "tile-meta"));
  return a;
}

function renderTiles(data) {
  detail.replaceChildren();
  const chosen = decodeURIComponent(location.hash.slice(1));
  const release = /^release-(\d+)$/.exec(chosen);
  const group = /^unassigned-(\d+)$/.exec(chosen);
  const item = release ? (data.releases || [])[Number(release[1]) - 1] : group ? (data.unassigned || [])[Number(group[1]) - 1] : null;
  if (item) {
    const back = el("a", "Release register");
    back.href = "#";
    const crumbs = el("nav", "", "crumbs");
    crumbs.append(back, el("span", "/", "sep"), el("span", release ? `Release ${release[1]}` : "Unassigned in-scope processes"));
    detail.append(crumbs);
    detail.append(release ? releaseCard(item, Number(release[1]) - 1) : groupBlock(item, true));
    return;
  }
  detail.append(el("h2", "Release register"), intro(data));
  (data.errors || []).forEach((message) => detail.append(el("p", message, "error")));
  const grid = el("div", "", "tile-grid");
  (data.production || []).forEach((row) => grid.append(tile("Production version", row.name, productionState(row), "")));
  (data.releases || []).forEach((r, index) => {
    const lines = r.lines.length;
    const processes = r.lines.reduce((n, line) => n + (line.processes || []).length, 0);
    grid.append(tile("Release", `Release ${index + 1}`,
      `${lines} scope line${lines === 1 ? "" : "s"} · ${processes} process${processes === 1 ? "" : "es"}`, "#release-" + (index + 1)));
  });
  (data.unassigned || []).forEach((g, index) => {
    const where = [g.application_name, g.pillar_name, g.module].filter(Boolean).join(" / ");
    grid.append(tile("Unassigned", where, `${g.processes.length} in-scope process${g.processes.length === 1 ? "" : "es"}`, "#unassigned-" + (index + 1)));
  });
  if (!grid.childNodes.length) grid.append(el("p", "Nothing is registered yet.", "empty"));
  detail.append(grid);
}

load();
