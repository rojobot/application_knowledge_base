// Zoom, pan and full-screen controls for a rendered process map. Shared by the admin viewer and the read-only site.
// addMapControls(box) is called with the .map element after Mermaid has put its SVG inside it.

function addMapControls(box) {
  const svg = box.querySelector("svg");
  if (!svg || box.querySelector(".map-controls")) return;
  box.classList.add("map-zoomable");
  box.tabIndex = 0;
  box.setAttribute("aria-label", "Process map. Use plus and minus to zoom, arrow keys to move, F for full screen.");
  svg.style.maxWidth = "none";
  svg.removeAttribute("height");
  let scale = 1;

  const bar = document.createElement("div");
  bar.className = "map-controls";
  bar.setAttribute("role", "toolbar");
  bar.setAttribute("aria-label", "Map controls");
  const button = (label, title, handler) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "map-btn";
    b.textContent = label;
    b.title = title;
    b.setAttribute("aria-label", title);
    b.addEventListener("click", handler);
    bar.append(b);
    return b;
  };

  function apply(next, anchor) {
    const before = { w: svg.getBoundingClientRect().width };
    scale = Math.min(8, Math.max(0.5, next));
    svg.style.width = scale * 100 + "%";
    box.classList.toggle("zoomed", scale > 1.01);
    if (anchor && before.w) {
      const ratio = svg.getBoundingClientRect().width / before.w;
      box.scrollLeft = (box.scrollLeft + anchor.x) * ratio - anchor.x;
      box.scrollTop = (box.scrollTop + anchor.y) * ratio - anchor.y;
    }
    level.textContent = Math.round(scale * 100) + "%";
  }

  button("−", "Zoom out", () => apply(scale / 1.25));
  const level = document.createElement("span");
  level.className = "map-level";
  level.setAttribute("aria-live", "polite");
  level.textContent = "100%";
  bar.append(level);
  button("+", "Zoom in", () => apply(scale * 1.25));
  button("Fit", "Fit the map to the width", () => { apply(1); box.scrollTo(0, 0); });
  const full = button("Full screen", "Show the map full screen", toggleFull);
  box.prepend(bar);

  function toggleFull() {
    if (document.fullscreenElement === box) document.exitFullscreen();
    else if (box.requestFullscreen) box.requestFullscreen().catch(() => box.classList.toggle("map-full"));
    else box.classList.toggle("map-full");
  }
  document.addEventListener("fullscreenchange", () => {
    const on = document.fullscreenElement === box;
    box.classList.toggle("map-full", on);
    full.textContent = on ? "Exit full screen" : "Full screen";
  });

  // Ctrl + wheel zooms around the pointer; a plain wheel scrolls the page as usual.
  box.addEventListener("wheel", (event) => {
    if (!event.ctrlKey) return;
    event.preventDefault();
    const r = box.getBoundingClientRect();
    apply(scale * (event.deltaY < 0 ? 1.15 : 1 / 1.15), { x: event.clientX - r.left, y: event.clientY - r.top });
  }, { passive: false });

  // Drag to pan once the map is larger than its frame.
  let drag = null;
  box.addEventListener("pointerdown", (event) => {
    if (event.target.closest(".map-controls, a")) return;
    if (box.scrollWidth <= box.clientWidth && box.scrollHeight <= box.clientHeight) return;
    drag = { x: event.clientX, y: event.clientY, left: box.scrollLeft, top: box.scrollTop };
    box.setPointerCapture(event.pointerId);
    box.classList.add("panning");
  });
  box.addEventListener("pointermove", (event) => {
    if (!drag) return;
    box.scrollLeft = drag.left - (event.clientX - drag.x);
    box.scrollTop = drag.top - (event.clientY - drag.y);
  });
  const stop = (event) => {
    if (!drag) return;
    drag = null;
    box.classList.remove("panning");
    if (box.hasPointerCapture(event.pointerId)) box.releasePointerCapture(event.pointerId);
  };
  box.addEventListener("pointerup", stop);
  box.addEventListener("pointercancel", stop);

  box.addEventListener("keydown", (event) => {
    if (event.target !== box) return;
    const step = 80;
    if (event.key === "+" || event.key === "=") apply(scale * 1.25);
    else if (event.key === "-" || event.key === "_") apply(scale / 1.25);
    else if (event.key === "0") { apply(1); box.scrollTo(0, 0); }
    else if (event.key === "f" || event.key === "F") toggleFull();
    else if (event.key === "ArrowLeft") box.scrollLeft -= step;
    else if (event.key === "ArrowRight") box.scrollLeft += step;
    else if (event.key === "ArrowUp") box.scrollTop -= step;
    else if (event.key === "ArrowDown") box.scrollTop += step;
    else return;
    event.preventDefault();
  });
}
