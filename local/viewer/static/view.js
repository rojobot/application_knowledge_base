// List or Tiles: one choice for every page of the admin viewer (About excepted), kept in this browser. The switch is added to
// the page header. Processes and Tiles are two pages, so the switch moves between them; every other page listens for the
// "rexview" event and redraws itself.
const rexView = (() => {
  const path = location.pathname.replace(/\/+$/, "") || "/";
  const embedded = /[?&]embed=1/.test(location.search);
  const read = () => {
    try { return localStorage.getItem("view") === "tiles" ? "tiles" : "list"; } catch (error) { return "list"; }
  };
  let current = read();

  function sync() {
    document.querySelectorAll("[data-view]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.view === current ? "true" : "false"));
  }

  function mount() {
    const header = document.querySelector("header");
    if (!header || header.querySelector("[data-view]")) return;
    let tools = header.querySelector(".tools");
    if (!tools) {
      tools = document.createElement("div");
      tools.className = "tools";
      header.append(tools);
    }
    const group = document.createElement("span");
    group.className = "view-toggle";
    group.setAttribute("role", "group");
    group.setAttribute("aria-label", "Show lists or tiles");
    for (const [view, label] of [["list", "List"], ["tiles", "Tiles"]]) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "tool-btn";
      b.dataset.view = view;
      b.textContent = label;
      group.append(b);
    }
    tools.prepend(group);
    group.addEventListener("click", (event) => {
      const button = event.target.closest("[data-view]");
      if (button) set(button.dataset.view);
    });
  }

  // The tile address (#app/pillar/module/area/process) of a process on the Tiles page.
  async function tileHash(id) {
    try {
      const tree = await (await fetch("/api/tree")).json();
      for (const app of tree.applications) for (const pillar of app.pillars) for (const module of pillar.modules) {
        const areas = [{ id: "OVERVIEW", processes: module.overview || [] }, ...module.areas];
        for (const area of areas) if (area.processes.some((p) => p.id === id)) {
          return "#" + [app.id, pillar.id, module.id, area.id, id].map(encodeURIComponent).join("/");
        }
      }
    } catch (error) { /* fall through to the top of the tiles */ }
    return "";
  }

  async function set(view) {
    current = view;
    try { localStorage.setItem("view", view); } catch (error) { /* not saved */ }
    sync();
    const hash = decodeURIComponent(location.hash.slice(1));
    if (path === "/" && view === "tiles") {
      location.href = "/tiles" + (hash ? await tileHash(hash) : "");
      return;
    }
    if (path === "/tiles" && view === "list") {
      const parts = hash.split("/").filter(Boolean);
      location.href = "/" + (parts.length >= 5 ? "#" + encodeURIComponent(parts[4]) : "");
      return;
    }
    window.dispatchEvent(new CustomEvent("rexview", { detail: view }));
  }

  // Arriving without a process chosen on the page that does not match the saved choice: go to the one that does.
  if (!embedded && !location.hash.slice(1)) {
    if (path === "/" && current === "tiles") location.replace("/tiles");
    if (path === "/tiles" && current === "list") location.replace("/");
  }
  mount();
  sync();
  return { get: () => current, set };
})();
