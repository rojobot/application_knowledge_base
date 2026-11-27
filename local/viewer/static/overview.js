// The module overview page (for example AHB-OVW-00): training for the module, its documents, and its process diagrams.
// Shared by the admin viewer and the read-only site. The host page passes a context object:
//   loadModule()          -> Promise of {module, training} (the module from the tree, and its training files)
//   fileHref(file)        -> link for a module document or diagram ({name, group, path, size_label})
//   trainingHref(path)    -> link for a training file path (output/published/<app>/<module>/Training/...)
//   processHref(id)       -> link that opens a process
//   trainingPageHref(id)  -> link to this module on the Training page, or "" when there is no such page

const OV_DOCUMENTS = [
  [/_review\.(html|md)$/i, "Process review", "Every process flow in the module on one page."],
  [/_sop\.(html|md)$/i, "Standard operating procedures", "Draft procedures for each job role in the module."],
  [/_configuration\.(html|md)$/i, "Configuration workbook", "Draft list of setup values and decisions for the business."],
  [/_process_flows\.vsdx$/i, "Process flows (Visio)", "All of the module's process flows as one Visio file."],
  [/_fit_gap\.xlsx$/i, "Fit-gap workbook", "Excel workbook for assessing fit and gap."],
  [/_test_scripts\.xlsx$/i, "Test scripts (Excel)", "The module's draft test scripts as an Excel workbook."],
  [/_archimate\.xml$/i, "ArchiMate model", "Open in the Archi modelling tool."],
];
const OV_TYPE_NAMES = {
  html: "Web page", md: "Web page", vsdx: "Visio file", xlsx: "Excel file", xml: "ArchiMate file", bpmn: "BPMN file",
  png: "Image", pdf: "PDF", docx: "Word file", pptx: "PowerPoint file", mp4: "Video", zip: "Zip file", yaml: "YAML file", yml: "YAML file",
};
// Types that open in the browser tab; everything else downloads.
const OV_OPENS_IN_PAGE = new Set(["html", "md", "pdf", "mp4", "png", "yaml", "yml"]);

function ovEl(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

function ovExt(path) {
  const m = String(path).toLowerCase().match(/\.([a-z0-9]+)$/);
  return m ? m[1] : "";
}

function ovLink(href, text, ext) {
  const a = ovEl("a", "", text);
  a.href = href;
  if (OV_OPENS_IN_PAGE.has(ext)) { a.target = "_blank"; a.rel = "noopener"; } else a.setAttribute("download", "");
  return a;
}

function ovFileMeta(file) {
  const ext = ovExt(file.path || file.name);
  return [OV_TYPE_NAMES[ext] || ext.toUpperCase(), file.size_label].filter(Boolean).join(" · ");
}

function ovCard(title, intro) {
  const card = ovEl("section", "ov-card");
  card.append(ovEl("h3", "", title));
  if (intro) card.append(ovEl("p", "ov-intro", intro));
  return card;
}

function moduleOverview(proc, ctx) {
  const root = ovEl("div", "overview");
  const summary = ovEl("p", "ov-summary", "Loading the module summary…");
  const trainingCard = ovCard("Training", "Training materials for this module.");
  trainingCard.append(ovEl("p", "empty", "Loading…"));
  root.append(summary, trainingCard, documentsCard(proc, ctx), diagramsCard(proc, ctx, null));

  ctx.loadModule().then(({ module, training }) => {
    const names = {};
    const procs = [];
    if (module) module.areas.forEach((area) => area.processes.forEach((p) => { names[p.id] = p.name; procs.push(p); }));
    const found = training || { module_files: [], processes: {} };
    const withTraining = procs.filter((p) => (found.processes[p.id] || []).length);
    const mapped = procs.filter((p) => p.has_map).length;
    summary.textContent = `${proc.module_id} ${proc.module_name}: ${procs.length} processes, ${mapped} with process maps, ${withTraining.length} with training.`;
    fillTraining(trainingCard, proc, ctx, found, procs, withTraining);
    root.replaceChild(diagramsCard(proc, ctx, names), root.lastChild);
  }).catch(() => {
    summary.textContent = "";
    trainingCard.replaceChildren(ovEl("h3", "", "Training"), ovEl("p", "empty", "The training list could not be loaded. Reload the page."));
  });
  return root;
}

function fileRows(files, ctx) {
  const list = ovEl("ul", "ov-files");
  files.forEach((f) => {
    const li = ovEl("li");
    if (f.url) {
      // A web link (video or tutorial), not a file in the site.
      const a = ovEl("a", "", f.title);
      a.href = f.url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      li.append(a, ovEl("span", "meta", ["Link", f.size_label].filter(Boolean).join(" · ")));
    } else {
      li.append(ovLink(ctx.trainingHref(f.path), f.title, f.type), ovEl("span", "meta", ovFileMeta(f)));
    }
    list.append(li);
  });
  return list;
}

function fillTraining(card, proc, ctx, found, procs, withTraining) {
  card.replaceChildren(ovEl("h3", "", "Training"));
  const total = (found.module_files || []).length + withTraining.reduce((n, p) => n + found.processes[p.id].length, 0);
  if (!total) card.append(ovEl("p", "ov-empty", "No training materials yet for this module."));
  if ((found.module_files || []).length) {
    card.append(ovEl("h4", "", "For the whole module"), fileRows(found.module_files, ctx));
  }
  if (withTraining.length) {
    const details = ovEl("details", "ov-by-process");
    details.open = withTraining.length <= 6;
    details.append(ovEl("summary", "", `By process (${withTraining.length} of ${procs.length} processes have training)`));
    withTraining.forEach((p) => {
      const block = ovEl("div", "ov-proc");
      const head = ovEl("div", "ov-proc-head");
      const link = ovEl("a", "", `${p.id} ${p.name}`);
      link.href = ctx.processHref(p.id);
      head.append(link);
      block.append(head, fileRows(found.processes[p.id], ctx));
      details.append(block);
    });
    card.append(details);
  }
  const pageHref = ctx.trainingPageHref ? ctx.trainingPageHref(proc.module_id) : "";
  if (pageHref) {
    const more = ovEl("p", "ov-more");
    const a = ovEl("a", "", "See this module on the Training page");
    a.href = pageHref;
    more.append(a);
    card.append(more);
  }
}

function documentsCard(proc, ctx) {
  const card = ovCard("Documents", "Generated from the catalogue for this module.");
  const files = (proc.files || []).filter((f) => f.group === "module" || f.group === "archimate");
  if (!files.length) {
    card.append(ovEl("p", "ov-empty", "No documents have been published for this module."));
    return card;
  }
  const list = ovEl("ul", "ov-docs");
  const rank = (f) => { const i = OV_DOCUMENTS.findIndex((d) => d[0].test(f.name)); return i < 0 ? 99 : i; };
  [...files].sort((a, b) => rank(a) - rank(b) || a.name.localeCompare(b.name)).forEach((file) => {
    const known = OV_DOCUMENTS.find((d) => d[0].test(file.name));
    const li = ovEl("li", "ov-doc");
    const text = ovEl("div");
    text.append(ovLink(ctx.fileHref(file), known ? known[1] : file.name, ovExt(file.name)));
    if (known) text.append(ovEl("div", "ov-desc", known[2]));
    li.append(text, ovEl("span", "meta", ovFileMeta(file)));
    list.append(li);
  });
  card.append(list);
  return card;
}

function diagramsCard(proc, ctx, names) {
  const card = ovCard("Process diagrams", "One diagram per process that has level 4 steps. Open the process to see its map on screen; download the file to use it in a modelling tool.");
  let any = false;
  [["bpmn", "BPMN files"], ["preview", "Preview images"]].forEach(([key, label]) => {
    const files = (proc.files || []).filter((f) => f.group === key);
    if (!files.length) return;
    any = true;
    const details = ovEl("details", "ov-diagrams");
    details.append(ovEl("summary", "", `${label} (${files.length})`));
    const list = ovEl("ul", "ov-files");
    files.forEach((file) => {
      const id = file.name.replace(/\.[^.]+$/, "");
      const li = ovEl("li");
      const view = ovEl("a", "", names && names[id] ? `${id} ${names[id]}` : id);
      view.href = ctx.processHref(id);
      li.append(view, ovLink(ctx.fileHref(file), key === "preview" ? "Open image" : "Download", key === "preview" ? "png" : "bpmn"), ovEl("span", "meta", ovFileMeta(file)));
      list.append(li);
    });
    details.append(list);
    card.append(details);
  });
  if (!any) card.append(ovEl("p", "ov-empty", "No diagrams have been published for this module."));
  return card;
}

// Process page (owner, 2026-11-13): the files for this process and its module, read from the module overview's published
// list: this process's own BPMN file and preview image first, then the module's documents (Visio, fit-gap workbook, review,
// SOP, configuration, test scripts, ArchiMate model). fileHref(file) turns a published path into a link.
function processFilesSection(proc, moduleFiles, fileHref) {
  const box = ovEl("section", "proc-files");
  const own = (moduleFiles || []).filter((f) => (f.group === "bpmn" || f.group === "preview") && f.name.replace(/\.[^.]+$/, "") === proc.id);
  const docs = (moduleFiles || []).filter((f) => f.group === "module" || f.group === "archimate");
  box.append(ovEl("h3", "", own.length + docs.length ? `Files (${own.length + docs.length})` : "Files"));
  if (!own.length && !docs.length) {
    box.append(ovEl("p", "ov-empty", "No files have been published for this process or its module."));
    return box;
  }
  const list = ovEl("ul", "ov-docs");
  own.forEach((file) => {
    const li = ovEl("li", "ov-doc");
    const text = ovEl("div");
    const bpmn = file.group === "bpmn";
    text.append(ovLink(fileHref(file), bpmn ? "Process map (BPMN)" : "Process map (image)", bpmn ? "bpmn" : "png"));
    text.append(ovEl("div", "ov-desc", bpmn ? "This process's map, for a BPMN modelling tool." : "This process's map as a picture."));
    li.append(text, ovEl("span", "meta", ovFileMeta(file)));
    list.append(li);
  });
  const rank = (f) => { const i = OV_DOCUMENTS.findIndex((d) => d[0].test(f.name)); return i < 0 ? 99 : i; };
  [...docs].sort((a, b) => rank(a) - rank(b) || a.name.localeCompare(b.name)).forEach((file) => {
    const known = OV_DOCUMENTS.find((d) => d[0].test(file.name));
    const li = ovEl("li", "ov-doc");
    const text = ovEl("div");
    text.append(ovLink(fileHref(file), known ? known[1] : file.name, ovExt(file.name)));
    text.append(ovEl("div", "ov-desc", (known ? known[2] + " " : "") + `For the whole ${proc.module_id} module.`));
    li.append(text, ovEl("span", "meta", ovFileMeta(file)));
    list.append(li);
  });
  box.append(list);
  return box;
}

// Process page: the training files for one process, and a marker on each step that was written from a step guide.
// hrefFor(path) turns a training path into a link. Returns the section (empty when there is nothing to show).
function processTrainingSection(proc, files, hrefFor, pageHref, moduleFiles) {
  const box = ovEl("section", "proc-training");
  box.append(ovEl("h3", "", files.length ? `Training (${files.length})` : "Training"));
  if (!files.length) {
    box.append(ovEl("p", "ov-empty", "No training materials yet for this process."));
  } else {
    box.append(fileRows(files, { trainingHref: hrefFor }));
  }
  if (moduleFiles && moduleFiles.length) {
    box.append(ovEl("h4", "", `For the whole ${proc.module_id} module (${moduleFiles.length})`));
    box.append(fileRows(moduleFiles, { trainingHref: hrefFor }));
  }
  if (pageHref) {
    const p = ovEl("p", "ov-more");
    const a = ovEl("a", "", "See this module on the Training page");
    a.href = pageHref;
    p.append(a);
    box.append(p);
  }
  return box;
}

// A step has training when it came from a step guide and the process has a training file to open.
function markTrainingSteps(container, proc, files, hrefFor) {
  if (!files.length) return 0;
  let marked = 0;
  container.querySelectorAll(".step-row[data-step]").forEach((row) => {
    const step = (proc.steps || []).find((s) => s.id === row.dataset.step);
    if (!step || !step.stepguide) return;
    // The guide this step was matched to, at its page when the match is known; otherwise the first training file.
    const f = (step.training_file && files.find((x) => x.path.split("/").pop() === step.training_file)) || files[0];
    const page = f && step.training_file && f.path.split("/").pop() === step.training_file ? step.training_page : 0;
    const a = ovEl("a", "step-training", page ? `Training p.${page}` : "Training");
    a.href = hrefFor(f.path) + (page && ovExt(f.path) === "pdf" ? `#page=${page}` : "");
    a.title = page ? `Training available: ${f.title}, page ${page} (best match)` : `Training available: ${f.title}`;
    if (OV_OPENS_IN_PAGE.has(ovExt(f.path))) { a.target = "_blank"; a.rel = "noopener"; } else a.setAttribute("download", "");
    row.append(a);
    marked += 1;
  });
  return marked;
}

// Legacy applications (owner, 2026-11-11; legacy_map.py). A legacy application's processes map to their replacements.
// legacyBanner(proc): the marker on a process of a legacy application, naming the applications that replace it.
// legacySection(proc, processHref): on a legacy process, the replacement processes and a step map (each legacy step and
// the replacement steps it maps to, "No equivalent", or "Not mapped yet"); on a replacement process, the legacy processes
// it replaces and which of its steps are new. null when neither applies.
function legacyBanner(proc) {
  if (!proc.legacy_app) return null;
  const names = (proc.legacy_app.replaced_by || []).map((app) => app.name).join(" and ");
  const box = ovEl("p", "legacy-banner");
  box.append(ovEl("strong", "", "Legacy application. "),
    document.createTextNode(`${proc.application} is being replaced${names ? " by " + names : ""}. This process records how the work is done today; the map below shows where each step goes.`));
  return box;
}

function legacyProcLink(ref, processHref) {
  const a = ovEl("a", "", `${ref.id} ${ref.name}`);
  a.href = processHref(ref.id);
  return a;
}

function legacySection(proc, processHref) {
  const steps = proc.steps || [];
  if ((proc.replaced_by || []).length) {
    const own = proc.legacy_app ? "legacy" : "interim";   // a legacy application's process, or an interim one (XAP-NSI)
    const card = ovCard("Replaced by", `Each ${own} step and the steps of the replacement processes it maps to.`);
    card.classList.add("legacy-map");
    const list = ovEl("ul", "legacy-targets");
    proc.replaced_by.forEach((ref) => { const li = ovEl("li"); li.append(legacyProcLink(ref, processHref)); list.append(li); });
    card.append(list);
    const table = ovEl("table", "legacy-steps");
    const head = ovEl("tr");
    head.append(ovEl("th", "", own === "legacy" ? "Legacy step" : "Interim step"));
    proc.replaced_by.forEach((ref) => head.append(ovEl("th", "", ref.id)));
    table.append(head);
    steps.forEach((step) => {
      const row = ovEl("tr");
      row.append(ovEl("td", "", `${step.id} ${step.name}`));
      const mapped = step.maps_to || [];
      if (step.mapped && !mapped.length) {
        const cell = ovEl("td", "legacy-none", "No equivalent" + (step.notes ? ": " + step.notes : ""));
        cell.colSpan = proc.replaced_by.length;
        row.append(cell);
      } else if (!step.mapped) {
        const cell = ovEl("td", "legacy-none", "Not mapped yet");
        cell.colSpan = proc.replaced_by.length;
        row.append(cell);
      } else {
        proc.replaced_by.forEach((ref) => {
          const hits = mapped.filter((m) => m.process === ref.id);
          row.append(ovEl("td", hits.length ? "" : "legacy-none", hits.length ? hits.map((m) => `${m.step} ${m.name}`).join("\n") : "—"));
        });
      }
      table.append(row);
    });
    card.append(table);
    return card;
  }
  if ((proc.replaces || []).length) {
    const card = ovCard("Replaces (legacy and interim)", "Legacy and interim processes whose steps map to this process. A step no legacy step maps to is new.");
    card.classList.add("legacy-map");
    const list = ovEl("ul", "legacy-targets");
    proc.replaces.forEach((ref) => { const li = ovEl("li"); li.append(legacyProcLink(ref, processHref)); list.append(li); });
    card.append(list);
    const table = ovEl("table", "legacy-steps");
    const head = ovEl("tr");
    head.append(ovEl("th", "", "Step"), ovEl("th", "", "Legacy steps"));
    table.append(head);
    steps.forEach((step) => {
      const row = ovEl("tr");
      row.append(ovEl("td", "", `${step.id} ${step.name}`));
      const from = step.legacy_steps || [];
      row.append(ovEl("td", from.length ? "" : "legacy-new", from.length ? from.map((m) => `${m.process} ${m.step} ${m.name}`).join("\n") : "New: no legacy step"));
      table.append(row);
    });
    card.append(table);
    return card;
  }
  return null;
}

// The heading above the legacy applications in the application tree (they are listed last, server.py _tree).
// Monthly integration attestation (XAP-ATT, owner 2026-11-12; server.py resolve_attestations). On a cross-application
// process: "Attested monthly by <attestation>"; on an attestation process: "Attests <source process>". null when neither.
function attestationLine(proc, processHref) {
  const by = proc.attested_by || [];
  if (!proc.attests && !by.length) return null;
  const line = ovEl("p", "attest-line");
  if (proc.attests) {
    line.append(ovEl("strong", "", "Attests "), legacyProcLink(proc.attests, processHref));
  } else {
    line.append(ovEl("strong", "", "Attested monthly by "));
    by.forEach((ref, i) => { if (i) line.append(document.createTextNode(", ")); line.append(legacyProcLink(ref, processHref)); });
  }
  return line;
}

function legacyTreeHeading() {
  const head = ovEl("p", "legacy-heading", "Legacy applications (being replaced)");
  head.setAttribute("role", "heading");
  head.setAttribute("aria-level", "2");
  return head;
}

// The heading above each Map tier in the application tree (server.py tier_order: Front office, ..., Shared services,
// Legacy). The Legacy tier keeps its own marked heading.
function tierTreeHeading(tier) {
  if (tier.id === "legacy") return legacyTreeHeading();
  const head = ovEl("p", "tier-heading", tier.name);
  head.setAttribute("role", "heading");
  head.setAttribute("aria-level", "2");
  return head;
}

// "Legacy · replaced by Oracle Fusion Cloud and Octave EAM", the tree note for a legacy application.
function legacyMeta(app, meta) {
  if (!app.legacy) return meta;
  return ["Legacy", meta].filter(Boolean).join(" · ");
}

// The legend under a process map (owner, 2026-11-11). The shapes and colours match rexflow.mermaid_flow: events are green
// pills, decisions amber diamonds, system steps blue boxes, a person's steps white boxes, a hand-over to another process a
// thick blue border, and each band a lane (the role or system that does the step).
function mapLegend() {
  const box = ovEl("details", "map-legend");
  box.open = true;
  box.append(ovEl("summary", "", "Legend"));
  const list = ovEl("ul");
  [["lg-event", "Start or end", "where the process begins, or one of its outcomes"],
   ["lg-person", "Step done by a person", "a task in a role's lane"],
   ["lg-system", "Step done by a system", "an automatic task in a system's lane"],
   ["lg-decision", "Decision", "exactly one branch is taken; each arrow is labelled with its answer"],
   ["lg-handover", "Hand-over", "continues in another process; select the box to open it"],
   ["lg-lane", "Lane", "the role or system that does the steps inside the band"]].forEach(([cls, name, text]) => {
    const li = ovEl("li");
    const words = ovEl("span");
    words.append(ovEl("strong", "", name), document.createTextNode(": " + text));
    li.append(ovEl("span", "lg-swatch " + cls), words);
    list.append(li);
  });
  box.append(list);
  return box;
}
