const moduleEl = document.getElementById("interview-module");
const statusEl = document.getElementById("interview-status");
const sectionsEl = document.getElementById("interview-sections");

let editable = false;
let modules = [];
let viewMode = rexView.get();
const fieldsEl = moduleEl.closest(".upload-fields");
const tilesEl = el("div", "tile-grid");
const crumbsEl = el("nav", "crumbs");
tilesEl.hidden = true;
crumbsEl.hidden = true;
statusEl.before(crumbsEl, tilesEl);
window.addEventListener("rexview", (event) => { viewMode = event.detail; applyView(); });
window.addEventListener("hashchange", () => { if (viewMode === "tiles") applyView(); });

// Tiles: one tile per module; a tile opens that module's questions. The hash is the module ID.
function applyView() {
  const tiles = viewMode === "tiles";
  if (fieldsEl) fieldsEl.hidden = tiles;
  tilesEl.hidden = true;
  crumbsEl.hidden = true;
  sectionsEl.hidden = false;
  if (!modules.length) return;
  if (!tiles) {
    loadModule(moduleEl.value).catch(() => { statusEl.textContent = "The questions could not be loaded."; });
    return;
  }
  const wanted = decodeURIComponent(location.hash.slice(1));
  const found = modules.find((m) => m.id === wanted);
  tilesEl.replaceChildren();
  for (const m of modules) {
    const a = el("a", "tile");
    a.href = "#" + encodeURIComponent(m.id);
    a.append(el("span", "tile-id", m.id), el("span", "tile-name", m.name), el("span", "tile-meta", `${m.answered} of ${m.questions} answered`));
    tilesEl.append(a);
  }
  if (found) {
    crumbsEl.hidden = false;
    crumbsEl.replaceChildren();
    const all = el("a", "", "Modules");
    all.href = "#";
    crumbsEl.append(all, el("span", "sep", "/"), el("span", "", `${found.name} (${found.id})`));
    moduleEl.value = found.id;
    loadModule(found.id).catch(() => { statusEl.textContent = "The questions could not be loaded."; });
  } else {
    sectionsEl.hidden = true;
    sectionsEl.replaceChildren();
    statusEl.textContent = `${modules.length} modules. Choose one to answer its questions.`;
    tilesEl.hidden = false;
  }
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function relevanceLabel(value) {
  if (value === "relevant") return "Relevant";
  if (value === "not_relevant") return "Not relevant";
  return "To be processed";
}

function attachmentList(question) {
  const list = el("ul", "interview-files");
  if (!question.attachments.length) {
    list.append(el("li", "muted", "No file attached."));
    return list;
  }
  for (const file of question.attachments) {
    const item = el("li");
    const link = el("a", "", file.file.replace(/^\d{8}-\d{6}-/, ""));
    link.href = `/interview/files/${encodeURIComponent(question.id)}/${encodeURIComponent(file.file)}`;
    link.target = "_blank";
    link.rel = "noopener";
    const badge = el("span", "relevance " + (file.relevance || "pending"), relevanceLabel(file.relevance));
    item.append(link, " ", badge);
    if (file.note) item.append(el("p", "answer-meta", file.note));
    list.append(item);
  }
  return list;
}

function questionCard(moduleId, question, reload) {
  const card = el("article", "question");
  const shared = question.shared_with.length ? `Shared with ${question.shared_with.join(", ")}` : "This module";
  card.append(el("p", "q-id", `${question.id} · ${shared}`), el("h3", "q-text", question.name));
  const label = el("label", "answer-field", "Answer");
  const input = el("textarea");
  input.rows = 3;
  input.maxLength = 5000;
  input.value = question.answer || "";
  input.disabled = !editable;
  label.append(input);
  const controls = el("div", "answer-form-controls");
  const save = el("button", "answer-edit", "Save answer");
  save.type = "button";
  save.disabled = !editable;
  const message = el("span", "save-message");
  controls.append(save, message);
  save.addEventListener("click", async () => {
    save.disabled = true;
    message.className = "save-message";
    message.textContent = "Saving…";
    try {
      const response = await fetch(`/api/interview/${encodeURIComponent(moduleId)}/${encodeURIComponent(question.id)}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ answer: input.value }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "The answer could not be saved.");
      message.classList.add("success");
      message.textContent = "Saved.";
      window.setTimeout(reload, 400);
    } catch (error) {
      message.classList.add("error");
      message.textContent = error.message;
      save.disabled = false;
    }
  });
  const fileLabel = el("label", "answer-field", "Attach a file");
  const file = el("input");
  file.type = "file";
  file.disabled = !editable;
  fileLabel.append(file);
  file.addEventListener("change", async () => {
    const chosen = file.files && file.files[0];
    if (!chosen) return;
    message.className = "save-message";
    message.textContent = "Checking the file…";
    save.disabled = true;
    file.disabled = true;
    try {
      const response = await fetch(
        `/api/interview/${encodeURIComponent(moduleId)}/${encodeURIComponent(question.id)}/attachment?name=${encodeURIComponent(chosen.name)}`,
        { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: chosen },
      );
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "The file could not be saved.");
      message.classList.add("success");
      message.textContent = relevanceLabel(result.attachment.relevance) + ". " + result.attachment.note;
      window.setTimeout(reload, 700);
    } catch (error) {
      message.classList.add("error");
      message.textContent = error.message;
      save.disabled = !editable;
      file.disabled = !editable;
    }
  });
  card.append(label, controls, fileLabel, attachmentList(question));
  return card;
}

function render(moduleId, data) {
  const answered = data.sections.reduce((sum, section) => sum + section.questions.filter((q) => q.answer || q.attachments.length).length, 0);
  const total = data.sections.reduce((sum, section) => sum + section.questions.length, 0);
  statusEl.textContent = `${data.name}: ${answered} of ${total} answered.`;
  sectionsEl.replaceChildren();
  data.sections.forEach((section, index) => {
    const block = el("details", "qa-module");
    block.open = index === 0;
    const done = section.questions.filter((q) => q.answer || q.attachments.length).length;
    block.append(el("summary", "", `${section.name}: ${done} of ${section.questions.length}`));
    const body = el("div", "qa-body");
    section.questions.forEach((question) => body.append(questionCard(moduleId, question, () => loadModule(moduleId))));
    block.append(body);
    sectionsEl.append(block);
  });
}

async function loadModule(moduleId) {
  sectionsEl.replaceChildren();
  statusEl.textContent = "Loading questions.";
  const response = await fetch("/api/interview/" + encodeURIComponent(moduleId));
  const data = await response.json();
  if (!response.ok) {
    statusEl.textContent = data.error || "The questions could not be loaded.";
    return;
  }
  editable = Boolean(data.editable);
  render(moduleId, data);
}

async function init() {
  try {
    const response = await fetch("/api/interview");
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "The questions could not be loaded.");
    editable = Boolean(data.editable);
    if (!data.modules.length) {
      statusEl.textContent = "No interview questions are listed yet.";
      return;
    }
    modules = data.modules;
    for (const module of data.modules) {
      const option = el("option", "", `${module.name} (${module.id}): ${module.answered} of ${module.questions}`);
      option.value = module.id;
      moduleEl.append(option);
    }
    moduleEl.addEventListener("change", () => loadModule(moduleEl.value).catch(() => {
      statusEl.textContent = "The questions could not be loaded.";
    }));
    if (viewMode === "tiles") applyView();
    else await loadModule(moduleEl.value);
  } catch (error) {
    statusEl.textContent = error.message || "The questions could not be loaded.";
  }
}

init();
