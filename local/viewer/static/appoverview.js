// The application overview graphic, shared by the local viewer (applications.html) and the published Home page.
// The SVG is drawn by app_overview.py from app_connections.yaml; this script puts it on the page, turns each connection
// into a link to its XAP module, and lists the connections as text under the drawing.
const rexAppOverview = (() => {
  const VIA = { OIC: "Oracle Integration Cloud", AIS: "Azure Integration Services", direct: "Direct link" };

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function list(payload, href) {
    const details = el("details", "ao-list");
    details.append(el("summary", "", "Connections as a list (" + payload.connections.length + ")"));
    const wrap = el("div", "ao-table-wrap");
    wrap.style.overflowX = "auto";
    const table = el("table", "ao-table");
    const head = el("tr");
    ["From", "To", "Through", "What moves", "Flows"].forEach((label) => head.append(el("th", "", label)));
    const thead = el("thead");
    thead.append(head);
    table.append(thead);
    const body = el("tbody");
    for (const row of payload.connections) {
      const tr = el("tr");
      const link = el("td");
      const target = href(payload.links[row.catalog] || {});
      if (target) { const a = el("a", "", row.catalog); a.href = target; link.append(a); } else link.textContent = row.catalog;
      tr.append(el("td", "", row.from_name), el("td", "", row.to_name), el("td", "", VIA[row.via] || row.via), el("td", "", row.what), link);
      body.append(tr);
    }
    table.append(body);
    wrap.append(table);
    details.append(wrap);
    return details;
  }

  // Sign-in through Microsoft Entra ID (ISC-01): the band across the top of the drawing, as a table of each application's
  // sign-in and provisioning. Payloads without an identity register (an older site) get no table.
  function identityList(payload) {
    const rows = payload.identity || [];
    const details = el("details", "ao-list ao-identity-list");
    details.append(el("summary", "", "Sign-in as a list (" + rows.length + ")"));
    const wrap = el("div", "ao-table-wrap");
    wrap.style.overflowX = "auto";
    const table = el("table", "ao-table");
    const head = el("tr");
    ["Application", "Sign-in", "Provisioning", "Note"].forEach((label) => head.append(el("th", "", label)));
    const thead = el("thead");
    thead.append(head);
    table.append(thead);
    const body = el("tbody");
    for (const row of rows) {
      const tr = el("tr");
      tr.append(el("td", "", row.name), el("td", "", row.sign_in), el("td", "", row.provisioning), el("td", "", row.note));
      body.append(tr);
    }
    table.append(body);
    wrap.append(table);
    details.append(wrap);
    return details;
  }

  // The drawing again, in the browser. render(drawing, style) lays out and draws the SVG the way app_overview.py (_layout and
  // render_svg) does, from the inputs app_overview_payload carries as `drawing`; the Python code is the one place that holds
  // the rules and the constants. The Map uses it when applications are hidden, so the tiers, boxes, gutters, bars and viewBox
  // fit what is left. `style` is the <style> element of the published SVG (one copy of the CSS). Numbers are written the way
  // Python's :.1f and :.0f write them (a value exactly half way goes to the even digit), so the output can be compared.
  function fixed(x, digits) {
    const scale = digits ? 10 : 1;
    const twice = x * scale * 2;
    if (Number.isInteger(x * (digits ? 4 : 2)) && Number.isInteger(twice) && twice % 2 !== 0) {   // exactly half way
      const low = Math.floor(x * scale);
      return ((low % 2 === 0 ? low : low + 1) / scale).toFixed(digits);
    }
    return x.toFixed(digits);
  }
  const f1 = (x) => fixed(x, 1);
  const f0 = (x) => fixed(x, 0);
  const esc = (v) => String(v).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const attr = (v) => esc(v).replace(/"/g, "&quot;");
  const token = (v) => String(v).replace(/[^A-Za-z0-9_-]/g, "");

  function marker(via) {
    via = token(via);
    return `<marker id="ao-arrow-${via}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" ` +
      `orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ao-m-${via}"/></marker>`;
  }

  function layout(d) {
    const { BOX_W, BOX_H, SLOT, LANE, TOP, GAP_Y, MARGIN, ID_BAND_H, ID_BAND_GAP, HUB_IDS } = d.constants;
    const conns = d.connections;
    const geo = {};
    const ends = new Map();                             // node ID -> [[connection index, "from" | "to"]]
    const addEnd = (id, end) => { if (!ends.has(id)) ends.set(id, []); ends.get(id).push(end); };
    conns.forEach((conn, i) => {
      if (!HUB_IDS.includes(conn.via)) return;
      addEnd(conn.from, [i, "from"]);
      if (conn.to !== "ALL") addEnd(conn.to, [i, "to"]);
    });
    const key = (end) => end[0] + ":" + end[1];
    const slot = {}, laneX = {};
    let x = MARGIN;
    const tiers = [];
    const top = TOP + (d.identity && d.identity.length ? ID_BAND_H + ID_BAND_GAP : 0);
    let bottom = top;
    for (const tier of d.tiers) {
      const order = tier.apps.flatMap((n) => ends.get(n) || []);
      const gutter = Math.max(1, order.length) * LANE + 8;
      const left = x + 10 + gutter + 12;
      let y = top;
      for (const n of tier.apps) {
        const mine = ends.get(n) || [];
        const h = Math.max(BOX_H, 12 + mine.length * SLOT);
        geo[n] = { x: left + BOX_W / 2, y: y + h / 2, w: BOX_W, h, left, top: y };
        mine.forEach((end, k) => { slot[key(end)] = y + (k + 1) * h / (mine.length + 1); });
        y += h + GAP_Y;
      }
      order.forEach((end, j) => { laneX[key(end)] = x + 14 + j * LANE; });
      const width = 10 + gutter + 12 + BOX_W + 12;
      tiers.push({ name: tier.name, x, w: width });
      bottom = Math.max(bottom, y - GAP_Y);
      x += width + MARGIN;
    }
    const width = x;
    const bandBottom = bottom + 16;
    const bars = {};
    let y = bandBottom + 26;
    for (const hubId of HUB_IDS) {
      const mine = [];
      conns.forEach((c, i) => { if (c.via === hubId) mine.push(i); });
      const h = 12 + Math.max(1, mine.length) * LANE;
      const lane = {};
      mine.forEach((i, k) => { lane[i] = y + 8 + k * LANE; });
      bars[hubId] = { x: MARGIN, y, w: width - 2 * MARGIN, h, lane };
      y += h + 16;
    }
    const height = y + 44;
    const paths = [];
    let over = 0;
    conns.forEach((conn, i) => {
      const a = geo[conn.from];
      let pts;
      if (HUB_IDS.includes(conn.via)) {
        const by = bars[conn.via].lane[i];
        const lx = laneX[i + ":from"];
        pts = [[a.left, slot[i + ":from"]], [lx, slot[i + ":from"]], [lx, by]];
        if (conn.to === "ALL") pts.push([lx - 60, by]);
        else {
          const b = geo[conn.to];
          const tx = laneX[i + ":to"], ty = slot[i + ":to"];
          pts.push([tx, by], [tx, ty], [b.left - 1, ty]);
        }
      } else {
        const b = geo[conn.to];
        if (Math.abs(a.x - b.x) < 1) {                  // the same column: straight down or up between the boxes
          pts = a.y < b.y ? [[a.x, a.top + a.h], [b.x, b.top - 1]] : [[a.x, a.top], [b.x, b.top + b.h + 1]];
        } else {                                        // across columns: above the boxes
          const line = top - 14 - over * LANE;
          over += 1;
          pts = [[a.x, a.top], [a.x, line], [b.x, line], [b.x, b.top - 1]];
        }
      }
      paths.push("M" + pts.map(([px, py]) => f1(px) + "," + f1(py)).join(" L"));
    });
    return { geo, tiers, bandBottom, bars, paths, width, height };
  }

  function render(d, style) {
    const { MARGIN, ID_BAND_H, ID_BAND_GAP, HUB_IDS } = d.constants;
    const nodes = {};
    for (const node of d.nodes) nodes[node.id] = node;
    const conns = d.connections;
    const { geo, tiers, bandBottom, bars, paths, width, height } = layout(d);
    const hasId = !!(d.identity && d.identity.length);
    const off = hasId ? ID_BAND_H + ID_BAND_GAP : 0;
    const out = [`<svg class="ao-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${f0(width)} ${f0(height)}" role="img" ` +
      `aria-label="Application overview: front office, back office and reporting applications, with the data moved ` +
      `between them by Oracle Integration Cloud and Azure Integration Services">`,
      style || "", "<defs>" + ["oic", "ais", "direct"].map(marker).join("") + "</defs>"];
    if (hasId) {
      const tip = d.identity.map((r) => `${r.name}: ${r.sign_in} sign-in, ${r.provisioning} provisioning`).join("; ");
      out.push(`<g class="ao-identity" data-identity="${attr(d.provider)}"><rect class="ao-idband" x="${MARGIN}" ` +
        `y="14" width="${f1(width - 2 * MARGIN)}" height="${ID_BAND_H}" rx="6"/><text class="ao-idname" ` +
        `x="${f1(width / 2)}" y="${f1(14 + ID_BAND_H / 2 + 5)}">${esc(d.band_text)}</text>` +
        `<title>${esc(d.band_text + ". " + tip)}</title></g>`);
    }
    for (const tier of tiers) {
      out.push(`<g class="ao-tier"><rect class="ao-band" x="${f1(tier.x)}" y="${14 + off}" width="${f1(tier.w)}" ` +
        `height="${f1(bandBottom - 14 - off)}" rx="8"/><text class="ao-tiername" x="${f1(tier.x + 12)}" ` +
        `y="${36 + off}">${esc(tier.name)}</text></g>`);
    }
    out.push(`<text class="ao-tiername" x="${f1(width - MARGIN - 4)}" y="${f1(bandBottom + 18)}" text-anchor="end">` +
      `Integration</text>`);
    for (const hubId of HUB_IDS) {
      const bar = bars[hubId], node = nodes[hubId];
      out.push(`<g class="ao-node ao-hub ao-hub-${token(hubId).toLowerCase()}" data-node="${attr(hubId)}"><rect class="ao-box" ` +
        `x="${f1(bar.x)}" y="${f1(bar.y)}" width="${f1(bar.w)}" height="${f1(bar.h)}" rx="6"/>` +
        `<text class="ao-hubname" x="${f1(bar.x + bar.w - 10)}" y="${f1(bar.y + bar.h / 2 + 5)}">` +
        `${esc(node.label)}</text><title>${esc(node.title)}</title></g>`);
    }
    const lines = conns.map((conn, i) => {
      const via = token(conn.via).toLowerCase();
      const tbd = conn.what.includes("TBD") ? " ao-tbd" : "";
      const end = conn.to === "ALL" ? "all subscribers" : nodes[conn.to].title;
      const tip = `${nodes[conn.from].title} to ${end} via ${conn.via}: ${conn.what} (${conn.catalog})`;
      return `<a class="ao-conn ao-${via}${tbd}" data-module="${attr(conn.catalog)}" data-via="${attr(conn.via)}" ` +
        `data-from="${attr(conn.from)}" data-to="${attr(conn.to)}" href="#">` +
        `<path d="${paths[i]}" marker-end="url(#ao-arrow-${via})"/><path class="ao-hit" d="${paths[i]}"/>` +
        `<title>${esc(tip)}</title></a>`;
    });
    out.push('<g class="ao-lines">' + lines.join("") + "</g>");
    for (const node of d.nodes) {
      if (node.kind !== "app") continue;
      const g = geo[node.id];
      out.push(`<a class="ao-app" data-app="${attr(node.id)}" href="#">` +
        `<g class="ao-node" data-node="${attr(node.id)}"><rect class="ao-box" x="${f1(g.left)}" y="${f1(g.top)}" ` +
        `width="${g.w}" height="${f1(g.h)}" rx="6"/>` +
        `<text class="ao-name" x="${f1(g.x)}" y="${f1(g.y + 5)}">${esc(node.label)}</text>` +
        `<title>${esc(node.title)}</title></g></a>`);
    }
    const ly = height - 30;
    const legend = [["oic", "Oracle Integration Cloud (OIC)", MARGIN + 6], ["ais", "Azure Integration Services (AIS)", MARGIN + 286],
      ["direct", "Direct link", MARGIN + 586]];
    for (const [via, text, lx] of legend) {
      out.push(`<g class="ao-conn ao-${via}"><path d="M${lx},${ly} L${lx + 36},${ly}"/></g>` +
        `<text class="ao-sub" x="${lx + 44}" y="${ly + 4}">${esc(text)}</text>`);
    }
    out.push(`<text class="ao-sub" x="${MARGIN + 6}" y="${ly + 22}">${esc(d.legend_note)}</text>`);
    out.push("</svg>");
    return out.join("");
  }

  // load() resolves to the payload; href(link) gives the URL of a module from {path, process}, or "" for none.
  async function mount(target, { load, href }) {
    let payload;
    try { payload = await load(); } catch (error) { target.hidden = true; return; }
    const holder = el("div", "ao-graphic");
    holder.innerHTML = payload.svg;   // generated by app_overview.py from the repository's own YAML
    for (const anchor of holder.querySelectorAll("a[data-module]")) {
      const target_ = href(payload.links[anchor.dataset.module] || {});
      if (target_) anchor.setAttribute("href", target_);
      else anchor.removeAttribute("href");
    }
    // Each application box opens that application (Purview its module), drilling down from there to the module tiles.
    for (const anchor of holder.querySelectorAll("a[data-app]")) {
      const target_ = href((payload.app_links || {})[anchor.dataset.app] || {});
      if (target_) anchor.setAttribute("href", target_);
      else anchor.removeAttribute("href");
    }
    const note = el("p", "ao-note", "Hover a line for what it carries. Lines through Oracle Integration Cloud carry Oracle connections; lines through Azure Integration Services carry the other Microsoft connections. Select an application to open it, or a line to open its cross-application module.");
    note.style.color = "var(--muted)";
    note.style.fontSize = "13px";
    const lists = [list(payload, href)];
    if (payload.identity && payload.identity.length) lists.push(identityList(payload));
    target.replaceChildren(holder, note, ...lists);
  }

  return { mount, render };
})();
