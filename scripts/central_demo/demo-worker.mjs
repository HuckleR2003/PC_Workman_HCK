// PC Workman Central demo: the Python side, in a Web Worker so the page never freezes.
// Loads Pyodide (CPython in WebAssembly) from this folder, unpacks the code of the public
// demo repository (pcw_central, unchanged) and answers the page's API calls from memory.
// No request leaves for any other address: the only downloads are the files next to this one.
import { loadPyodide } from "./py/pyodide.mjs";

let mod = null;
let ready = null;
const say = (stage) => postMessage({ stage });

// What Pyodide printed last before it gave up ("Failed to load ...: request failed"): its error itself
// often says only "exit(1)", so the page gets both and can tell a failed download from the rest.
let lastErr = "";
const keepErr = console.error.bind(console);
console.error = (...a) => { lastErr = a.map(String).join(" ").slice(0, 300); keepErr(...a); };

async function boot(lang) {
  say("runtime");
  const py = await loadPyodide({ indexURL: new URL("./py/", import.meta.url).href, stdout: () => {}, stderr: () => {} });
  say("code");
  const res = await fetch(new URL("./central_py.zip?v=__PYZIP_VERSION__", import.meta.url));
  if (!res.ok) throw new Error("code_" + res.status);
  py.unpackArchive(await res.arrayBuffer(), "zip", { extractDir: "/home/pyodide/app" });
  py.runPython("import sys; sys.path.insert(0, '/home/pyodide/app')");
  say("school");
  mod = py.pyimport("pcw_webdemo");
  mod.start(lang || "");
  say("ready");
}

onmessage = async (e) => {
  const m = e.data || {};
  if (m.kind === "start") {
    ready = ready || boot(m.lang).catch((err) => { postMessage({ stage: "error", detail: [String(err && err.message || err), lastErr].filter(Boolean).join(" | ") }); throw err; });
    return;
  }
  try {
    await ready;
    const out = JSON.parse(mod.request(m.method, m.path, m.body || ""));
    postMessage({ id: m.id, out });
  } catch (err) {
    postMessage({ id: m.id, out: { status: 0, data: { error: "net" } } });
  }
};
