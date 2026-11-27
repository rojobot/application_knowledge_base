// Test script card, shared by the Test scripts page. Renders one script with its steps table.

function statedPath(text) {
  const nav = String(text || "").match(/Navigator > [^.\n]+/);
  if (nav) return nav[0].replace(/\s+/g, " ").trim();
  const path = String(text || "").match(/Path(?:\s+[A-Z])?:\s*[^.\n]+/);
  if (!path) return "";
  return path[0].replace(/^Path(?:\s+[A-Z])?:\s*/, "").trim();
}

function statedInstruction(cite) {
  const quoted = String(cite || "").match(/'([^']*Navigat[^']*)'/i);
  return quoted ? quoted[1] : "";
}

function catalogStep(steps, catalogId) {
  return (steps || []).find((step) => catalogId === step.id || String(catalogId || "").endsWith("-" + step.id));
}

function testScriptCard(script, open, catalogSteps) {
  const card = document.createElement("details");
  card.className = "test-script";
  if (open) card.open = true;
  const summary = document.createElement("summary");
  const id = document.createElement("span");
  id.className = "q-id";
  id.textContent = script.id;
  const name = document.createElement("span");
  name.className = "ts-name";
  name.textContent = script.name;
  const status = document.createElement("span");
  status.className = "status";
  status.textContent = script.status;
  summary.append(id, name, status);
  card.append(summary);
  const facts = [["Path", script.path], ["Preconditions", script.preconditions], ["Source", script.source]];
  const dl = document.createElement("dl");
  dl.className = "ts-facts";
  facts.filter(([, v]) => v).forEach(([k, v]) => {
    const dt = document.createElement("dt");
    dt.textContent = k;
    const dd = document.createElement("dd");
    dd.textContent = v;
    dl.append(dt, dd);
  });
  card.append(dl);
  const wrap = document.createElement("div");
  wrap.className = "ts-table-wrap";
  const table = document.createElement("table");
  table.className = "ts-steps";
  const head = document.createElement("tr");
  ["#", "Step", "Expected result", "Navigation", "Page"].forEach((h) => {
    const th = document.createElement("th");
    th.scope = "col";
    th.textContent = h;
    head.append(th);
  });
  const thead = document.createElement("thead");
  thead.append(head);
  const tbody = document.createElement("tbody");
  script.steps.forEach((step) => {
    const tr = document.createElement("tr");
    const cells = [String(step.n ?? ""), null, step.expected, null, step.page ? `p. ${step.page}` : ""];
    cells.forEach((value, col) => {
      const td = document.createElement("td");
      if (col === 1) {
        const d = document.createElement("div");
        d.textContent = step.description;
        td.append(d);
        const meta = [step.catalog_id, step.execution].filter(Boolean).join(" · ");
        if (meta) td.append(small(meta));
        if (step.notes) td.append(small(step.notes));
      } else if (col === 3) {
        const guide = catalogStep(catalogSteps, step.catalog_id);
        const path = (step.nav && step.nav.menu)
          || statedPath([guide && guide.name, guide && guide.notes].filter(Boolean).join(". "))
          || statedInstruction(step.nav && step.nav.cite);
        if (path) {
          const d = document.createElement("div");
          d.textContent = path;
          td.append(d);
          const bits = [step.nav && step.nav.page, step.nav && step.nav.action, step.nav && step.nav.id, step.nav && step.nav.status].filter(Boolean);
          if (bits.length) td.append(small(bits.join(" · ")));
        } else if (step.nav) {
          const d = document.createElement("div");
          d.textContent = step.nav.page || step.nav.id;
          td.append(d);
          td.append(small("The guide does not state a menu path"));
        } else {
          td.append(small("Not assigned"));
        }
      } else {
        td.textContent = value || "";
      }
      tr.append(td);
    });
    tbody.append(tr);
  });
  table.append(thead, tbody);
  wrap.append(table);
  card.append(wrap);
  return card;
}

function small(text) {
  const s = document.createElement("div");
  s.className = "ts-small";
  s.textContent = text;
  return s;
}
