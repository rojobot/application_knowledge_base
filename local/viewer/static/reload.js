// Shared by the Reload buttons. Reloading re-reads every catalog and can take up to a minute, so show that it is working
// and say what happened afterwards. work(body) refreshes the page from the server's reply.
async function rexReload(button, work) {
  let status = button.nextElementSibling;
  if (!status || !status.classList.contains("reload-status")) {
    status = document.createElement("span");
    status.className = "reload-status";
    status.setAttribute("role", "status");
    button.insertAdjacentElement("afterend", status);
  }
  const label = button.textContent;
  button.disabled = true;
  button.textContent = "Reloading…";
  status.className = "reload-status";
  status.textContent = "Re-reading the catalogs. This can take up to a minute.";
  try {
    const res = await fetch("/api/reload", { method: "POST" });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(body.error || `Reload failed (${res.status}).`);
    await work(body);
    status.textContent = "Reloaded at " + new Date().toLocaleTimeString();
  } catch (error) {
    status.className = "reload-status error";
    status.textContent = error.message;
  } finally {
    button.disabled = false;
    button.textContent = label;
  }
}
