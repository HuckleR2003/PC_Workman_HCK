// Screenshots of the Central demo as it runs on the site, for the Central pages.
// Starts a hidden Microsoft Edge (no window, no mouse), waits for Python to start in the page,
// opens each page and saves a PNG. Needs the site served locally, e.g. on http://localhost:8765.
//   node scripts/central_demo/shots.mjs <base url> <out dir> <name>=<lang>:<route> ...
import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { tmpdir } from "node:os";

const [base, outDir, ...jobs] = process.argv.slice(2);
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const port = 9333 + Math.floor(Math.random() * 400);
const prof = join(tmpdir(), "pcwc-shots-" + port);
mkdirSync(outDir, { recursive: true });
const edge = spawn(EDGE, ["--headless=new", "--disable-gpu", "--hide-scrollbars", `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, "--window-size=1920,1080", "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function target() {
  for (let i = 0; i < 50; i++) {
    try { const list = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); const p = list.find((t) => t.type === "page"); if (p) return p; } catch (e) { /* not up yet */ }
    await sleep(200);
  }
  throw new Error("edge did not start");
}

const t = await target();
const ws = new WebSocket(t.webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener("open", r, { once: true }));
let seq = 0; const wait = new Map();
ws.addEventListener("message", (e) => { const m = JSON.parse(e.data); if (m.id && wait.has(m.id)) { wait.get(m.id)(m); wait.delete(m.id); } });
const cdp = (method, params = {}) => new Promise((r) => { const id = ++seq; wait.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const evalJs = async (expr) => (await cdp("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;

await cdp("Page.enable");
await cdp("Emulation.setDeviceMetricsOverride", { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
let lastLang = "";
for (const job of jobs) {
  const [name, rest] = job.split("=");
  const [lang, ...r] = rest.split(":");
  const route = r.join(":");
  if (lang !== lastLang) {
    await cdp("Page.navigate", { url: `${base}/central/demo/app/?lang=${lang}#/${route}` });
    for (let i = 0; i < 120 && !(await evalJs("!document.getElementById('demoLoad') && !!document.querySelector('.content')")); i++) await sleep(500);
    lastLang = lang;
  } else {
    await evalJs(`location.hash = ${JSON.stringify("#/" + route)}`);
  }
  await sleep(3500);
  await evalJs("document.querySelector('.content') && document.querySelector('.content').scrollTo(0,0)");
  const shot = await cdp("Page.captureScreenshot", { format: "png" });
  writeFileSync(join(outDir, name + ".png"), Buffer.from(shot.result.data, "base64"));
  console.log("saved", name);
}
ws.close();
edge.kill();
