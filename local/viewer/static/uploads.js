const dropEl = document.getElementById("drop");
const inputEl = document.getElementById("file-input");
const statusEl = document.getElementById("upload-status");
const noteEl = document.getElementById("upload-note");
const body = document.querySelector("#upload-list tbody");
const processEl = document.getElementById("process-id");
const labelEl = document.getElementById("version-label");
let maxBytes = 0;
let files = [];
let viewMode = rexView.get();
const tableEl = document.getElementById("upload-list");
const tilesEl = document.createElement("div");
tilesEl.className = "tile-grid";
tableEl.before(tilesEl);
window.addEventListener("rexview", (event) => { viewMode = event.detail; applyView(); });

// Tiles: one tile per uploaded file, with the process it amends, its label, size and date.
function applyView() {
  const tiles = viewMode === "tiles";
  tableEl.hidden = tiles;
  tilesEl.hidden = !tiles;
  tilesEl.replaceChildren();
  if (!tiles) return;
  if (!files.length) {
    const p = document.createElement("p");
    p.className = "empty";
    p.textContent = "No files yet.";
    tilesEl.append(p);
  }
  for (const f of files) {
    const tile = document.createElement("div");
    tile.className = "tile";
    const bits = [["tile-id", f.process ? "Amends " + f.process : "Inbox"], ["tile-name", f.name],
      ["tile-meta", [f.label, fmtSize(f.size), f.uploaded].filter(Boolean).join(" · ")]];
    for (const [cls, value] of bits) {
      const span = document.createElement("span");
      span.className = cls;
      span.textContent = value;
      tile.append(span);
    }
    tilesEl.append(tile);
  }
}

function fmtSize(n) {
  return n < 1024 ? `${n} B` : n < 1048576 ? `${(n / 1024).toFixed(1)} KB` : `${(n / 1048576).toFixed(1)} MB`;
}

async function refresh() {
  const data = await (await fetch("/api/uploads")).json();
  maxBytes = data.max_bytes;
  noteEl.textContent = data.admin
    ? `Maximum ${fmtSize(maxBytes)} per file.`
    : "Uploads are disabled. Start the viewer with --admin to upload.";
  inputEl.disabled = !data.admin;
  dropEl.classList.toggle("disabled", !data.admin);
  files = data.files;
  body.replaceChildren();
  for (const f of data.files) {
    const tr = document.createElement("tr");
    for (const v of [f.name, f.process, f.label, fmtSize(f.size), f.uploaded]) {
      const td = document.createElement("td");
      td.textContent = v;
      tr.append(td);
    }
    body.append(tr);
  }
  if (!data.files.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 5;
    td.textContent = "No files yet.";
    tr.append(td);
    body.append(tr);
  }
  applyView();
}

async function uploadAll(files) {
  const results = [];
  for (const file of files) {
    if (file.size > maxBytes) {
      results.push(`${file.name}: too large`);
      continue;
    }
    try {
      const res = await fetch("/api/upload?name=" + encodeURIComponent(file.name) + "&process=" + encodeURIComponent(processEl.value.trim()) + "&label=" + encodeURIComponent(labelEl.value.trim()), {
        method: "POST",
        headers: { "Content-Type": "application/octet-stream" },
        body: file,
      });
      const out = await res.json();
      results.push(res.ok ? `${file.name}: uploaded` : `${file.name}: ${out.error}`);
    } catch (err) {
      results.push(`${file.name}: upload failed`);
    }
  }
  statusEl.textContent = results.join("  |  ");
  inputEl.value = "";
  refresh();
}

inputEl.addEventListener("change", () => uploadAll([...inputEl.files]));
dropEl.addEventListener("dragover", (e) => { e.preventDefault(); dropEl.classList.add("over"); });
dropEl.addEventListener("dragleave", () => dropEl.classList.remove("over"));
dropEl.addEventListener("drop", (e) => {
  e.preventDefault();
  dropEl.classList.remove("over");
  if (!dropEl.classList.contains("disabled")) uploadAll([...e.dataTransfer.files]);
});
refresh();
