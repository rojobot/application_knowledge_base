const treeEl = document.getElementById("qa-tree");
const statusEl = document.getElementById("qa-status");
let qaData = null;
let viewMode = rexView.get();
const tilesEl = document.createElement("div");
tilesEl.className = "tile-grid";
const crumbsEl = document.createElement("nav");
crumbsEl.className = "crumbs";
const moduleBody = document.createElement("div");
moduleBody.className = "qa-body";
tilesEl.hidden = true;
crumbsEl.hidden = true;
moduleBody.hidden = true;
treeEl.before(crumbsEl, tilesEl, moduleBody);
window.addEventListener("rexview", (event) => { viewMode = event.detail; applyView(); });
window.addEventListener("hashchange", () => { if (viewMode === "tiles") applyView(); });

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function stamp(h) {
  return h.received_at ? `Received ${h.received_at.replace("T", " ")}` : "Recorded before the history began";
}

function historyList(history) {
  const list = el("ol", "qa-history");
  for (const h of history) {
    const item = el("li");
    item.append(el("p", "answer-meta", `${h.seq}. ${stamp(h)}`), el("p", "", h.answer || "(no answer text)"));
    const bits = [h.respondent, h.interview_date, h.answer_source, h.evidence].filter(Boolean);
    if (bits.length) item.append(el("p", "answer-meta", bits.join(" · ")));
    list.append(item);
  }
  return list;
}

function addAnswerForm(q, reload) {
  const form = el("form", "answer-form");
  const fields = [
    ["Answer", "textarea", "New answer"],
    ["Evidence / Interview Notes", "textarea", "Evidence or interview notes"],
    ["Respondent", "text", "Respondent"],
    ["Interview Date", "date", "Interview date"],
  ];
  for (const [name, kind, label] of fields) {
    const wrap = el("label", "", label);
    const input = el(kind === "textarea" ? "textarea" : "input");
    if (kind !== "textarea") input.type = kind;
    if (kind === "textarea") input.rows = 3;
    input.name = name;
    wrap.append(input);
    form.append(wrap);
  }
  const controls = el("div", "answer-form-controls");
  const save = el("button", "", "Add answer");
  save.type = "submit";
  const message = el("span", "save-message");
  controls.append(save, message);
  form.append(controls);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    save.disabled = true;
    message.className = "save-message";
    message.textContent = "Saving…";
    const updates = Object.fromEntries([...form.elements].filter((x) => x.name).map((x) => [x.name, x.value]));
    try {
      const res = await fetch("/api/answer/" + encodeURIComponent(q.id), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ updates }),
      });
      const out = await res.json();
      if (!res.ok) throw new Error(out.error || "The answer could not be saved.");
      message.classList.add("success");
      message.textContent = out.message;
      window.setTimeout(reload, 600);
    } catch (error) {
      message.classList.add("error");
      message.textContent = error.message;
      save.disabled = false;
    }
  });
  return form;
}

function questionBlock(q, reload) {
  const card = el("article", "question");
  card.append(el("p", "q-id", `${q.module} · ${q.id}`), el("p", "q-text", q.text));
  if (q.also_in && q.also_in.length) {
    card.append(el("p", "answer-meta", "Also listed under: " + q.also_in.map((m) => `${m.name} (${m.id})`).join(", ")));
  }
  if (q.history.length) {
    card.append(el("p", "answer-meta", `${q.history.length} answer${q.history.length === 1 ? "" : "s"} received, oldest first`), historyList(q.history));
  } else if (q.answer) {
    card.append(el("p", "answer-meta", "Current answer (from the questionnaire workbook, no history yet)"), el("p", "answer", q.answer));
  } else {
    card.append(el("p", "status Unanswered", "Unanswered"));
  }
  if (q.editable) {
    const button = el("button", "answer-edit", "Add another answer");
    button.type = "button";
    button.addEventListener("click", () => {
      if (!card.querySelector("form")) card.append(addAnswerForm(q, reload));
    });
    card.append(button);
  } else {
    card.append(el("p", "answer-meta", "Answers cannot be added to this question here."));
  }
  return card;
}

async function loadModule(module, body) {
  body.replaceChildren(el("p", "muted", "Loading…"));
  const res = await fetch("/api/qa/" + encodeURIComponent(module.id));
  const data = await res.json();
  if (!res.ok) {
    body.replaceChildren(el("p", "error", data.error || "Could not load the questions."));
    return;
  }
  const reload = () => loadModule(module, body);
  body.replaceChildren(...data.questions.map((q) => questionBlock(q, reload)));
}

function moduleNode(module) {
  const details = el("details", "qa-module");
  details.append(el("summary", "", `${module.name} (${module.id}): ${module.answered} of ${module.questions} answered`));
  const body = el("div", "qa-body");
  details.append(body);
  details.addEventListener("toggle", () => {
    if (details.open && !body.dataset.loaded) {
      body.dataset.loaded = "1";
      loadModule(module, body).catch(() => body.replaceChildren(el("p", "error", "Could not load the questions.")));
    }
  });
  return details;
}

// Tiles: one tile per module (with its application and pillar); a tile opens that module's questions. The hash is the module ID.
function applyView() {
  const tiles = viewMode === "tiles";
  treeEl.hidden = tiles;
  tilesEl.hidden = true;
  crumbsEl.hidden = true;
  moduleBody.hidden = true;
  if (!tiles || !qaData) return;
  const wanted = decodeURIComponent(location.hash.slice(1));
  let found = null;
  tilesEl.replaceChildren();
  for (const app of qaData.applications) for (const pillar of app.pillars) for (const m of pillar.modules) {
    if (m.id === wanted) found = m;
    const a = el("a", "tile");
    a.href = "#" + encodeURIComponent(m.id);
    a.append(el("span", "tile-id", `${app.name} / ${pillar.name}`), el("span", "tile-name", `${m.name} (${m.id})`),
      el("span", "tile-meta", `${m.answered} of ${m.questions} answered`));
    tilesEl.append(a);
  }
  if (found) {
    crumbsEl.hidden = false;
    moduleBody.hidden = false;
    crumbsEl.replaceChildren();
    const all = el("a", "", "Modules");
    all.href = "#";
    crumbsEl.append(all, el("span", "sep", "/"), el("span", "", `${found.name} (${found.id})`));
    loadModule(found, moduleBody).catch(() => moduleBody.replaceChildren(el("p", "error", "Could not load the questions.")));
  } else {
    tilesEl.hidden = false;
  }
}

async function init() {
  try {
    const data = await (await fetch("/api/qa")).json();
    qaData = data;
    if (!data.applications.length) {
      statusEl.textContent = "No questions are registered.";
      return;
    }
    for (const app of data.applications) {
      const appEl = el("details", "qa-app");
      appEl.open = true;
      appEl.append(el("summary", "", app.name));
      for (const pillar of app.pillars) {
        const pEl = el("details", "qa-pillar");
        pEl.append(el("summary", "", pillar.name));
        pillar.modules.forEach((m) => pEl.append(moduleNode(m)));
        appEl.append(pEl);
      }
      treeEl.append(appEl);
    }
    applyView();
  } catch (error) {
    statusEl.textContent = "The questions could not be loaded.";
  }
}

init();
