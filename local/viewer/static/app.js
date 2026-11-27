// ?embed=1: shown inside the Tiles page, so only the process detail is displayed.
if (new URLSearchParams(location.search).has("embed")) document.documentElement.classList.add("embed");
const treeEl = document.getElementById("tree");
const detailEl = document.getElementById("detail");
initSplitter();

function initSplitter() {
  const layout = document.querySelector(".layout");
  const bar = document.getElementById("splitter");
  const min = 240;
  const max = () => Math.max(min, window.innerWidth - 320);
  const apply = (px) => {
    const width = Math.min(max(), Math.max(min, Math.round(px)));
    layout.style.setProperty("--tree-w", width + "px");
    bar.setAttribute("aria-valuenow", String(width));
    return width;
  };
  const saved = Number(localStorage.getItem("treeWidth"));
  if (saved) apply(saved);
  bar.addEventListener("pointerdown", (event) => {
    bar.setPointerCapture(event.pointerId);
    bar.classList.add("dragging");
    document.body.classList.add("resizing");
  });
  bar.addEventListener("pointermove", (event) => {
    if (!bar.hasPointerCapture(event.pointerId)) return;
    apply(event.clientX - layout.getBoundingClientRect().left);
  });
  const stop = (event) => {
    if (!bar.hasPointerCapture(event.pointerId)) return;
    bar.releasePointerCapture(event.pointerId);
    bar.classList.remove("dragging");
    document.body.classList.remove("resizing");
    localStorage.setItem("treeWidth", String(apply(event.clientX - layout.getBoundingClientRect().left)));
  };
  bar.addEventListener("pointerup", stop);
  bar.addEventListener("pointercancel", stop);
  bar.addEventListener("keydown", (event) => {
    const step = event.shiftKey ? 80 : 20;
    const now = document.getElementById("tree").getBoundingClientRect().width;
    if (event.key === "ArrowLeft") localStorage.setItem("treeWidth", String(apply(now - step)));
    else if (event.key === "ArrowRight") localStorage.setItem("treeWidth", String(apply(now + step)));
    else return;
    event.preventDefault();
  });
}
const searchEl = document.getElementById("search");
const scopeOnlyEl = document.getElementById("scope-only");
const l4OnlyEl = document.getElementById("l4-only");
const flagStatusEl = document.getElementById("flag-status");
const openIds = new Set();
let data = null;
let selected = "";
let primed = false;

if (window.mermaid) {
  mermaid.initialize({ startOnLoad: false, securityLevel: "antiscript", theme: "neutral" });
}

scopeOnlyEl.checked = localStorage.getItem("scopeOnly") === "1";
scopeOnlyEl.addEventListener("change", () => {
  localStorage.setItem("scopeOnly", scopeOnlyEl.checked ? "1" : "0");
  renderTree();
  if (selected) openProcess(selected);
});
l4OnlyEl.checked = localStorage.getItem("l4Only") === "1";
l4OnlyEl.addEventListener("change", () => {
  localStorage.setItem("l4Only", l4OnlyEl.checked ? "1" : "0");
  renderTree();
});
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
window.addEventListener("hashchange", () => {
  const id = decodeURIComponent(location.hash.slice(1));
  if (id && id !== selected) openProcess(id);
});

loadTree();

async function loadTree() {
  const res = await fetch("/api/tree");
  data = await res.json();
  if (!primed) {
    data.applications.forEach((app) => openIds.add(appKey(app)));
    primed = true;
  }
  renderTree();
  const id = decodeURIComponent(location.hash.slice(1));
  if (id) openProcess(id);
}

function reload() {
  return rexReload(document.getElementById("reload"), async (body) => {
    data = body;
    renderTree();
    if (selected) await openProcess(selected);
  });
}

function query() {
  return searchEl.value.trim().toLowerCase();
}

function hay(node) {
  return `${node.id} ${node.name}`.toLowerCase();
}

function visibleModule(module, q) {
  const overview = module.overview || [];
  if (!q || hay(module).includes(q)) return module;
  const matchedOverview = overview.filter((proc) => hay(proc).includes(q));
  const areas = [];
  for (const area of module.areas) {
    if (hay(area).includes(q)) {
      areas.push(area);
      continue;
    }
    const processes = area.processes.filter((proc) => hay(proc).includes(q));
    if (processes.length) areas.push({ ...area, processes });
  }
  if (!areas.length && !matchedOverview.length) return null;
  return { ...module, areas, overview: matchedOverview };
}

function inScopeModule(module) {
  const areas = [];
  for (const area of module.areas) {
    const processes = area.processes.filter((proc) => proc.in_scope);
    if (processes.length) areas.push({ ...area, processes });
  }
  const overview = module.overview || [];
  if (!areas.length && !overview.length) return null;
  return { ...module, areas, overview };
}

function withLevel4(module) {
  const overview = (module.overview || []).filter((proc) => proc.has_map);
  const areas = [];
  for (const area of module.areas) {
    const processes = area.processes.filter((proc) => proc.has_map);
    if (processes.length) areas.push({ ...area, processes });
  }
  if (!areas.length && !overview.length) return null;
  return { ...module, areas, overview };
}

function renderTree() {
  treeEl.replaceChildren();
  if (!data) return;
  const q = query();
  const scopeOnly = scopeOnlyEl.checked;
  const l4Only = l4OnlyEl.checked;
  let lastTier = null;   // the Map tier heading shown last (server.py tier_order)
  for (const app of data.applications) {
    const pillars = [];
    for (const pillar of app.pillars) {
      let listed = scopeOnly ? pillar.modules.map(inScopeModule).filter(Boolean) : pillar.modules;
      if (l4Only) listed = listed.map(withLevel4).filter(Boolean);
      if ((scopeOnly || l4Only) && !listed.length) continue;
      const modules = listed.map((module) => visibleModule(module, q)).filter(Boolean);
      if (q && !modules.length && !hay(pillar).includes(q)) continue;
      pillars.push({ pillar, modules: modules.length ? modules : listed });
    }
    if ((scopeOnly || l4Only) && app.pillars.length && !pillars.length) continue;
    if (q && !pillars.length && !hay(app).includes(q)) continue;
    if (app.tier && app.tier.id !== lastTier) { treeEl.append(tierTreeHeading(app.tier)); lastTier = app.tier.id; }
    treeEl.append(appView(app, pillars, Boolean(q)));
  }
  if (data.errors && data.errors.length) {
    const note = document.createElement("p");
    note.className = "error";
    note.textContent = data.errors.join(" ");
    treeEl.append(note);
  }
}

function appKey(app) {
  return "app:" + app.id;
}

function appView(app, pillars, forceOpen) {
  const wrap = document.createElement("section");
  wrap.className = app.legacy ? "app legacy" : "app";
  const key = appKey(app);
  const open = forceOpen || openIds.has(key);
  const count = pillars.reduce((n, { modules }) => n + modules.reduce((m, module) => m + processCount(module), 0), 0);
  const meta = legacyMeta(app, app.pillars.length ? `${count} processes` : "Planned");
  wrap.append(branchButton(app.name, key, "application", meta, open));
  if (!open) return wrap;
  if (!app.pillars.length) {
    const note = document.createElement("p");
    note.className = "placeholder";
    note.textContent = (app.note ? app.note + " " : "") + (app.legacy ? "Its processes appear here once they are mapped." :
      "Its pillars and modules appear here once its first catalog is registered.");
    wrap.append(note);
    return wrap;
  }
  pillars.forEach(({ pillar, modules }) => wrap.append(pillarView(pillar, modules, forceOpen)));
  return wrap;
}

function pillarView(pillar, modules, forceOpen) {
  const wrap = document.createElement("section");
  wrap.className = "group";
  const open = forceOpen || openIds.has(pillar.id);
  const count = modules.reduce((n, module) => n + processCount(module), 0);
  wrap.append(branchButton(pillar.name, pillar.id, "pillar", `${count} processes`, open));
  if (open) modules.forEach((module) => wrap.append(moduleView(module, forceOpen)));
  return wrap;
}

function moduleView(module, forceOpen) {
  const wrap = document.createElement("div");
  wrap.className = "module";
  const open = forceOpen || openIds.has(module.id);
  const row = document.createElement("div");
  row.className = "module-row";
  row.append(branchButton(`${module.id} ${module.name}`, module.id, "module", `${processCount(module)}`, open));
  row.append(moduleScopeBox(module));
  wrap.append(row);
  if (open) {
    if (module.overview && module.overview.length) wrap.append(processList(module.overview, "module-overview"));
    module.areas.forEach((area) => wrap.append(areaView(area, forceOpen)));
  }
  return wrap;
}

function fullModule(id) {
  for (const app of data.applications)
    for (const pillar of app.pillars)
      for (const module of pillar.modules) if (module.id === id) return module;
  return null;
}

function moduleScopeBox(module) {
  const full = fullModule(module.id) || module;
  const procs = [...(full.overview || []), ...full.areas.flatMap((area) => area.processes)];
  return groupScopeBox(procs, "module", module.id, `module ${module.id} ${module.name}`);
}

function fullArea(id) {
  for (const app of data.applications)
    for (const pillar of app.pillars)
      for (const module of pillar.modules)
        for (const area of module.areas) if (area.id === id) return area;
  return null;
}

function groupScopeBox(procs, kind, id, what) {
  const inCount = procs.filter((proc) => proc.in_scope).length;
  const label = document.createElement("label");
  label.className = "flag module-flag";
  label.title = `Mark every process in this ${kind} as in scope or out of scope`;
  
  // In scope checkbox
  const boxScope = document.createElement("input");
  boxScope.type = "checkbox";
  boxScope.checked = procs.length > 0 && inCount === procs.length;
  boxScope.indeterminate = inCount > 0 && inCount < procs.length;
  boxScope.disabled = !data.admin || !procs.length;
  boxScope.setAttribute("aria-label", `In scope: ${what}`);
  
  // Admin only checkbox (hide from non-administrators)
  const boxAdmin = document.createElement("input");
  boxAdmin.type = "checkbox";
  boxAdmin.checked = false;
  boxAdmin.disabled = !data.admin || !procs.length;
  boxAdmin.setAttribute("aria-label", `Hide from non-administrators: ${what}`);
  boxScope.addEventListener("change", async () => {
    const wanted = boxScope.checked;
    boxScope.disabled = true;
    flagStatusEl.className = "";
    flagStatusEl.textContent = "Saving…";
    try {
      const res = await fetch(`/api/${kind}-flags/` + encodeURIComponent(id), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ in_scope: wanted }),
      });
      const result = await res.json();
      if (!res.ok) throw new Error(result.error || "The change could not be saved.");
      procs.forEach((proc) => { proc.in_scope = wanted; });
      flagStatusEl.textContent = "";
      renderTree();
      if (selected) openProcess(selected);
    } catch (error) {
      boxScope.checked = !wanted;
      boxScope.disabled = false;
      flagStatusEl.className = "error";
      flagStatusEl.textContent = error.message;
    }
  });
  const span = document.createElement("span");
  span.textContent = "In scope";
  label.append(boxScope, span);
  return label;
}

function areaView(area, forceOpen) {
  const wrap = document.createElement("div");
  wrap.className = "area";
  const open = forceOpen || openIds.has(area.id);
  const row = document.createElement("div");
  row.className = "module-row";
  row.append(branchButton(area.name, area.id, "area", area.processes.length ? `${area.processes.length}` : "", open));
  if (area.processes.length) row.append(groupScopeBox(fullArea(area.id).processes, "area", area.id, `area ${area.id} ${area.name}`));
  wrap.append(row);
  if (!open) return wrap;
  if (!area.processes.length && area.shared_with) {
    const note = document.createElement("p");
    note.className = "shared";
    note.textContent = `Shared chapter. The processes are under ${area.shared_with}.`;
    wrap.append(note);
    return wrap;
  }
  wrap.append(processList(area.processes));
  return wrap;
}

function processList(procs, extraClass) {
  const list = document.createElement("ul");
  list.className = extraClass ? `processes ${extraClass}` : "processes";
  procs.forEach((proc) => list.append(processView(proc)));
  return list;
}

function processView(proc) {
  const item = document.createElement("li");
  item.className = "process-row";
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "node process";
  if (proc.id === selected) btn.setAttribute("aria-current", "true");
  const id = document.createElement("span");
  id.className = "id";
  id.textContent = proc.id;
  const name = document.createElement("span");
  name.className = "name";
  name.textContent = proc.name;
  const meta = document.createElement("span");
  meta.className = "meta";
  const parts = [];
  if (proc.overview) parts.push("module files");
  else {
    if (proc.has_map) parts.push("map");
    if (proc.question_count) parts.push(`${proc.answered_count} of ${proc.question_count} answered`);
    else parts.push("no questions");
    if (proc.test_script_count) parts.push(`${proc.test_script_count} test script${proc.test_script_count === 1 ? "" : "s"}`);
  }
  meta.textContent = parts.join(" · ");
  btn.append(id, name, meta);
  btn.addEventListener("click", () => {
    const next = encodeURIComponent(proc.id);
    if (location.hash === "#" + next) openProcess(proc.id);
    else location.hash = next;
  });
  item.append(flagBox(proc, "in_scope", "In scope", "Mark this process as in scope"));
  item.append(btn);
  return item;
}

function stepList(proc) {
  const wrap = document.createElement("section");
  const head = document.createElement("h3");
  const scopeOnly = scopeOnlyEl.checked;
  const steps = scopeOnly ? proc.steps.filter((step) => step.in_scope) : proc.steps;
  head.textContent = `Steps (${steps.length})`;
  const list = document.createElement("ul");
  list.className = "steps";
  steps.forEach((step) => {
    const li = document.createElement("li");
    li.className = "step-row";
    li.dataset.step = step.id;
    const label = document.createElement("label");
    label.className = "flag";
    label.title = proc.in_scope ? "Mark this step as in scope" : "The process is out of scope, so its steps are too";
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = step.in_scope;
    box.disabled = !data.admin || !proc.in_scope;
    box.setAttribute("aria-label", `In scope: ${step.id} ${step.name}`);
    box.addEventListener("change", () => saveStepFlag(proc, step, box));
    const text = document.createElement("span");
    text.textContent = "In scope";
    label.append(box, text);
    const id = document.createElement("span");
    id.className = "id";
    id.textContent = step.id;
    const name = document.createElement("span");
    name.textContent = step.name;
    const meta = document.createElement("span");
    meta.className = "meta";
    meta.textContent = [step.type, step.lane, step.page ? `p. ${step.page}` : ""].filter(Boolean).join(" · ");
    li.append(label, id, name, meta);
    list.append(li);
  });
  wrap.append(head, list);
  return wrap;
}

async function saveStepFlag(proc, step, box) {
  const wanted = box.checked;
  box.disabled = true;
  flagStatusEl.className = "";
  flagStatusEl.textContent = "Saving…";
  try {
    const res = await fetch("/api/flags/" + encodeURIComponent(proc.id), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ step: step.id, in_scope: wanted }),
    });
    const result = await res.json();
    if (!res.ok) throw new Error(result.error || "The change could not be saved.");
    step.in_scope = wanted;
    flagStatusEl.textContent = "";
    if (scopeOnlyEl.checked) openProcess(selected);
    else box.disabled = false;
  } catch (error) {
    box.checked = !wanted;
    box.disabled = false;
    flagStatusEl.className = "error";
    flagStatusEl.textContent = error.message;
  }
}

function flagBox(proc, field, text, title) {
  const label = document.createElement("label");
  label.className = "flag";
  label.title = title;
  const box = document.createElement("input");
  box.type = "checkbox";
  box.checked = Boolean(proc[field]);
  box.disabled = !data.admin;
  box.setAttribute("aria-label", `${text}: ${proc.id} ${proc.name}`);
  box.addEventListener("change", async () => {
    const wanted = box.checked;
    box.disabled = true;
    flagStatusEl.className = "";
    flagStatusEl.textContent = "Saving…";
    try {
      const res = await fetch("/api/flags/" + encodeURIComponent(proc.id), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ [field]: wanted }),
      });
      const result = await res.json();
      if (!res.ok) throw new Error(result.error || "The change could not be saved.");
      proc[field] = wanted;
      flagStatusEl.textContent = "";
      renderTree();
      if (proc.id === selected) openProcess(selected);
    } catch (error) {
      box.checked = !wanted;
      box.disabled = false;
      flagStatusEl.className = "error";
      flagStatusEl.textContent = error.message;
    }
  });
  const span = document.createElement("span");
  span.textContent = text;
  label.append(box, span);
  return label;
}

function branchButton(label, id, kind, count, open) {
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
    if (openIds.has(id)) openIds.delete(id);
    else openIds.add(id);
    renderTree();
  });
  return btn;
}

function processCount(module) {
  return (module.overview || []).length + module.areas.reduce((n, area) => n + area.processes.length, 0);
}

async function openProcess(id) {
  selected = id;
  expandTo(id);
  renderTree();
  detailEl.replaceChildren(message("Loading the process…"));
  const res = await fetch("/api/process/" + encodeURIComponent(id));
  if (!res.ok) {
    detailEl.replaceChildren(message("That process is not in the catalog."));
    return;
  }
  renderDetail(await res.json());
}

// Opens every application, pillar, module and area. Processes are leaves, so this shows every process.
function expandAll() {
  if (!data) return;
  for (const app of data.applications) {
    openIds.add(appKey(app));
    for (const pillar of app.pillars) {
      openIds.add(pillar.id);
      for (const module of pillar.modules) {
        openIds.add(module.id);
        module.areas.forEach((area) => openIds.add(area.id));
      }
    }
  }
}

function expandTo(id) {
  if (!data) return;
  for (const app of data.applications) {
    for (const pillar of app.pillars) {
      for (const module of pillar.modules) {
        if ((module.overview || []).some((proc) => proc.id === id)) {
          openIds.add(appKey(app));
          openIds.add(pillar.id);
          openIds.add(module.id);
        }
        for (const area of module.areas) {
          if (area.processes.some((proc) => proc.id === id)) {
            openIds.add(appKey(app));
            openIds.add(pillar.id);
            openIds.add(module.id);
            openIds.add(area.id);
          }
        }
      }
    }
  }
}

function versionList(proc) {
  const box = document.createElement("section");
  box.className = "versions";
  const head = document.createElement("h3");
  head.textContent = "Versions";
  const list = document.createElement("ul");
  const orig = document.createElement("li");
  orig.textContent = "Original (catalog): shown below";
  list.append(orig);
  proc.custom_versions.forEach((v) => {
    const li = document.createElement("li");
    const a = document.createElement("a");
    a.href = `/uploads/files/${encodeURIComponent(v.name)}`;
    a.textContent = v.label || v.name;
    li.append("Custom: ", a, ` (${v.name}, ${v.uploaded})`);
    list.append(li);
  });
  box.append(head, list);
  return box;
}

function renderDetail(proc) {
  detailEl.replaceChildren();
  const crumb = document.createElement("p");
  crumb.className = "crumb";
  crumb.textContent = [proc.application, proc.pillar, `${proc.module_id} ${proc.module_name}`, proc.area_name].filter(Boolean).join(" / ");
  const title = document.createElement("h2");
  title.textContent = proc.overview ? `${proc.module_name}: module overview` : proc.name;
  const facts = document.createElement("ul");
  facts.className = "facts";
  const chips = proc.overview ? [proc.module_id] : [proc.id, proc.status, proc.node_type, proc.role, proc.page ? `p. ${proc.page}` : ""];
  chips.filter(Boolean).forEach((text) => {
    const li = document.createElement("li");
    li.textContent = text;
    facts.append(li);
  });
  detailEl.append(crumb, title, facts);
  if (!proc.overview) detailEl.prepend(markdownButton(proc));
  const legacyNote = legacyBanner(proc);   // a process of a legacy application (overview.js)
  if (legacyNote) detailEl.append(legacyNote);
  if (proc.overview) {
    detailEl.append(moduleOverview(proc, overviewContext(proc)));
    return;
  }
  if (proc.custom_versions && proc.custom_versions.length) detailEl.append(versionList(proc));
  if (proc.sources && proc.sources.length) detailEl.append(sourceList(proc.sources));
  if (proc.notes) {
    const notes = document.createElement("p");
    notes.className = "notes";
    notes.textContent = proc.notes;
    detailEl.append(notes);
  }
  if (proc.narrative) {
    const what = document.createElement("h3");
    what.textContent = "What this process does";
    const story = document.createElement("p");
    story.className = "narrative";
    story.textContent = proc.narrative;
    detailEl.append(what, story);
  }
  const mapHead = document.createElement("h3");
  mapHead.textContent = "Process map";
  detailEl.append(mapHead, mapBox(proc));
  if (proc.mermaid) detailEl.append(mapLegend());   // what the shapes mean (overview.js)
  const legacyMap = legacySection(proc, (id) => "#" + encodeURIComponent(id));   // legacy step map, or what this process replaces
  if (legacyMap) detailEl.append(legacyMap);
  const attest = attestationLine(proc, (id) => "#" + encodeURIComponent(id));   // monthly integration attestation (XAP-ATT)
  if (attest) detailEl.append(attest);
  const trainingFiles = proc.process_training || [];
  const trainingBox = processTrainingSection(proc, trainingFiles, (path) => "/" + path.split("/").map(encodeURIComponent).join("/"), "", proc.module_training_files || []);
  detailEl.append(trainingBox);
  if (proc.steps && proc.steps.length) {
    detailEl.append(stepList(proc));
    markTrainingSteps(detailEl, proc, trainingFiles, (path) => "/" + path.split("/").map(encodeURIComponent).join("/"));
  }
  const qHead = document.createElement("h3");
  qHead.textContent = proc.questions.length ? `Questions (${proc.questions.length})` : "Questions";
  detailEl.append(qHead);
  if (proc.questions.length) proc.questions.forEach((q) => detailEl.append(questionCard(q)));
  else detailEl.append(message("No questions are linked to this process."));
  const scripts = proc.test_scripts || [];
  const tHead = document.createElement("h3");
  tHead.textContent = "Test scripts";
  const tLine = document.createElement("p");
  if (scripts.length) {
    const link = document.createElement("a");
    link.href = "/tests#" + encodeURIComponent(proc.id);
    link.textContent = `Open the ${scripts.length} test script${scripts.length === 1 ? "" : "s"} for this process`;
    tLine.append(link);
  } else {
    tLine.className = "empty";
    tLine.textContent = "No test scripts have been generated for this process.";
  }
  detailEl.append(tHead, tLine);
}

// How the shared module overview (overview.js) finds data and builds links in this viewer.
function overviewContext(proc) {
  const enc = (path) => String(path).split("/").map(encodeURIComponent).join("/");
  return {
    loadModule: () => {
      let found = null;
      for (const app of data.applications) for (const pillar of app.pillars) for (const module of pillar.modules) {
        if (module.id === proc.module_id) found = module;
      }
      return Promise.resolve({ module: found, training: proc.training });
    },
    fileHref: (file) => `/output/published/${encodeURIComponent(proc.application_id)}/${encodeURIComponent(proc.module_id)}/${enc(file.path)}`,
    trainingHref: (path) => "/" + enc(path),
    processHref: (id) => "#" + encodeURIComponent(id),
    trainingPageHref: null,
  };
}

function sourceList(sources) {
  const list = document.createElement("ul");
  list.className = "sources";
  sources.forEach((src, i) => {
    const li = document.createElement("li");
    const label = document.createElement("span");
    label.className = "src-title";
    label.textContent = (i === 0 ? "Source: " : "Also cites: ") + src.title +
      (src.release ? ` (${src.release})` : "") + (src.page ? `, p. ${src.page}` : "");
    li.append(label);
    if (src.pdf_href) li.append(srcLink(src.pdf_href, src.page ? `PDF at p. ${src.page}` : "PDF"));
    if (src.url) {
      const isPdf = /\.pdf(\?|$)/i.test(src.url);
      const text = !isPdf ? "Help page" : (src.file ? "Online" : "PDF online (not downloaded)");
      li.append(srcLink(src.url, text));
    }
    list.append(li);
  });
  return list;
}

function srcLink(href, text) {
  const a = document.createElement("a");
  a.href = href;
  a.target = "_blank";
  a.rel = "noopener";
  a.textContent = text;
  return a;
}

function mapBox(proc) {
  const box = document.createElement("div");
  box.className = "map";
  box.id = "map";
  if (!proc.mermaid) {
    box.textContent = "No L4 flow has been drafted for this process.";
    return box;
  }
  if (!window.mermaid) {
    box.textContent = proc.mermaid;
    return box;
  }
  const id = "flow" + proc.id.replace(/[^A-Za-z0-9]/g, "") + String(Date.now());
  mermaid.render(id, proc.mermaid).then(({ svg }) => {
    if (selected === proc.id) {
      box.innerHTML = svg;
      addMapControls(box);
    }
  }).catch(() => {
    box.textContent = proc.mermaid;
  });
  return box;
}

function questionCard(q) {
  const card = document.createElement("article");
  card.className = "question";
  const id = document.createElement("p");
  id.className = "q-id";
  id.textContent = `${q.module} · ${q.id}`;
  const text = document.createElement("p");
  text.className = "q-text";
  text.textContent = q.text;
  const status = document.createElement("p");
  status.className = "status " + (q.status || "Unanswered");
  status.textContent = q.status || "Unanswered";
  card.append(id, text, status);
  if (q.editable) {
    const editButton = document.createElement("button");
    editButton.type = "button";
    editButton.className = "answer-edit";
    editButton.textContent = "Add answer";
    editButton.addEventListener("click", () => {
      if (!card.querySelector("form")) card.append(answerForm(q, editButton));
    });
    card.append(editButton);
  }
  if (q.answer) {
    const answer = document.createElement("p");
    answer.className = "answer";
    answer.textContent = q.answer;
    card.append(answer);
  }
  const bits = [q.respondent, q.interview_date, q.answer_source].filter(Boolean);
  if (q.evidence) bits.push(q.evidence);
  if (bits.length) {
    const meta = document.createElement("p");
    meta.className = "answer-meta";
    meta.textContent = bits.join(" · ");
    card.append(meta);
  }
  if (q.history && q.history.length) card.append(answerHistory(q.history));
  return card;
}

function answerHistory(history) {
  const details = document.createElement("details");
  details.className = "answer-history";
  const summary = document.createElement("summary");
  summary.textContent = `Answer history (${history.length})`;
  details.append(summary);
  const list = document.createElement("ol");
  for (const h of history) {
    const item = document.createElement("li");
    const when = document.createElement("p");
    when.className = "answer-meta";
    when.textContent = h.received_at ? `Received ${h.received_at.replace("T", " ")}` : "Recorded before the history began";
    const body = document.createElement("p");
    body.textContent = h.answer || "(no answer text)";
    const bits = [h.respondent, h.interview_date, h.answer_source, h.evidence].filter(Boolean);
    item.append(when, body);
    if (bits.length) {
      const meta = document.createElement("p");
      meta.className = "answer-meta";
      meta.textContent = bits.join(" · ");
      item.append(meta);
    }
    list.append(item);
  }
  details.append(list);
  return details;
}

function answerForm(q, editButton) {
  const form = document.createElement("form");
  form.className = "answer-form";
  const processId = selected;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const saveButton = form.querySelector('[type="submit"]');
    const messageEl = form.querySelector(".save-message");
    saveButton.disabled = true;
    messageEl.className = "save-message";
    messageEl.textContent = "Saving…";
    const updates = Object.fromEntries(
      [...form.elements]
        .filter((element) => element.name)
        .map((element) => [element.name, element.value])
    );
    try {
      const response = await fetch("/api/answer/" + encodeURIComponent(q.id), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ updates }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "The answer could not be saved.");
      messageEl.classList.add("success");
      messageEl.textContent = result.message;
      editButton.remove();
      window.setTimeout(() => openProcess(processId), 800);
    } catch (error) {
      messageEl.classList.add("error");
      messageEl.textContent = error.message;
      saveButton.disabled = false;
    }
  });

  addAnswerField(form, "Answer", q.answer, "textarea");
  addAnswerField(form, "Evidence / Interview Notes", q.evidence, "textarea");
  addAnswerField(form, "Respondent", q.respondent, "text");
  addAnswerField(form, "Interview Date", q.interview_date, "date");
  addAnswerField(form, "Answer Source", q.answer_source, "select",
    ["", "BA", "AI-assisted (BA reviewed)", "AI-conducted (respondent confirmed)"]);
  addAnswerField(form, "Agrees with Fact(s)?", q.agrees_with_facts, "select",
    ["", "Yes", "No", "Partly", "n/a"]);
  addAnswerField(form, "Disagreement Detail", q.disagreement_detail, "textarea");
  addAnswerField(form, "Carry into Oracle?", q.carry_into_oracle, "select",
    ["", "Yes - as is", "Yes - changed", "No - interim only", "Undecided"]);
  addAnswerField(form, "Re-stamp?", q.re_stamp, "select", ["", "Yes"]);

  const controls = document.createElement("div");
  controls.className = "answer-form-controls";
  const save = document.createElement("button");
  save.type = "submit";
  save.textContent = "Add answer";
  const cancel = document.createElement("button");
  cancel.type = "button";
  cancel.textContent = "Cancel";
  cancel.addEventListener("click", () => form.remove());
  controls.append(save, cancel);
  const messageEl = document.createElement("p");
  messageEl.className = "save-message";
  messageEl.setAttribute("role", "status");
  form.append(controls, messageEl);
  return form;
}

function addAnswerField(form, labelText, value, type, options = []) {
  const label = document.createElement("label");
  label.className = "answer-field";
  label.append(document.createTextNode(labelText));
  let input;
  if (type === "textarea") {
    input = document.createElement("textarea");
    input.rows = labelText === "Answer" ? 4 : 3;
  } else if (type === "select") {
    input = document.createElement("select");
    options.forEach((option) => {
      const choice = document.createElement("option");
      choice.value = option;
      choice.textContent = option || "—";
      input.append(choice);
    });
  } else {
    input = document.createElement("input");
    input.type = type;
  }
  input.name = labelText;
  input.value = value || "";
  if (type === "textarea" || type === "text") input.maxLength = labelText === "Respondent" ? 500 : 50000;
  label.append(input);
  form.append(label);
}

function message(text) {
  const p = document.createElement("p");
  p.className = "empty";
  p.textContent = text;
  return p;
}

// Export Markdown (2026-11-11): downloads the process as Markdown that can be loaded as a prompt (server.py renders it with
// process_markdown.py). Links into the viewer are made absolute so they still work from the downloaded file.
function markdownButton(proc) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "tool-btn export-md-btn";
  button.textContent = "Export Markdown";
  button.title = "Download this business process as a Markdown file that can be loaded as a prompt";
  button.addEventListener("click", () => {
    fetch("/api/process/" + encodeURIComponent(proc.id) + ".md").then((res) => {
      if (!res.ok) throw new Error(String(res.status));
      return res.text();
    }).then((text) => {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([text.replace(/\]\(\/#/g, `](${location.origin}/#`)], { type: "text/markdown;charset=utf-8" }));
      a.download = `${proc.id}.md`;
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    }).catch(() => { button.textContent = "Export not available"; button.disabled = true; });
  });
  return button;
}
