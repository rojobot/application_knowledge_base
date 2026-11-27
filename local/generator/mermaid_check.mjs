// Opens a page in headless Edge/Chrome through the DevTools protocol and prints the text of #result
// once the page sets document.title to DONE. Used by diagram_check.py; no packages needed. WebSocket is global in Node 22+;
// on Node 20.10 to 21 run it with node --experimental-websocket (diagram_check.py does).
//   node mermaid_check.mjs <browser exe> <page.html> <profile dir> [port]
import { spawn, execSync } from 'node:child_process';
import { pathToFileURL } from 'node:url';

const [browser, page, profile, portArg] = process.argv.slice(2);
const port = Number(portArg || 9333);
const child = spawn(browser, ['--headless=new', '--disable-gpu', '--no-sandbox', '--allow-file-access-from-files',
  `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore' });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function stop() {
  try { execSync(`taskkill /PID ${child.pid} /T /F`, { stdio: 'ignore' }); } catch { try { child.kill(); } catch {} }
}
async function getJson(path, init) {
  for (let i = 0; i < 100; i++) {
    try { return await (await fetch(`http://127.0.0.1:${port}${path}`, init)).json(); } catch { await sleep(200); }
  }
  throw new Error('browser did not start');
}

try {
  const target = await getJson('/json/new?' + pathToFileURL(page).href, { method: 'PUT' });
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
  let id = 0;
  const pending = new Map();
  ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } };
  const send = (method, params = {}) => new Promise((r) => { const n = ++id; pending.set(n, r); ws.send(JSON.stringify({ id: n, method, params })); });
  let out = null;
  for (let i = 0; i < 4800 && out === null; i++) {
    await sleep(500);
    const r = await send('Runtime.evaluate', { expression: "document.title === 'DONE' ? document.getElementById('result').textContent : null", returnByValue: true });
    if (r.result && r.result.result && r.result.result.value) out = r.result.result.value;
  }
  if (out === null) { console.error('timeout waiting for the page'); process.exitCode = 3; } else { console.log(out); }
  ws.close();
} catch (e) {
  console.error(String(e));
  process.exitCode = 4;
} finally {
  stop();
}
