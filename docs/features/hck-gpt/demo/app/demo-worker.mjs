// hck_GPT demo: the Python side, in a Web Worker so the page never freezes.
// Loads Pyodide (CPython in WebAssembly) from the copy the Central demo already serves, unpacks
// hck_GPT's public code and the simulated PC, and answers questions from memory.
// The only downloads are files of pcworkman.dev; nothing is sent anywhere.
import { loadPyodide } from "/central/demo/app/py/pyodide.mjs";

let mod = null;
let ready = null;
const say = (stage, extra) => postMessage(Object.assign({ stage }, extra || {}));

async function boot(lang) {
  say("runtime");
  const py = await loadPyodide({ indexURL: new URL("/central/demo/app/py/", self.location.origin).href, stdout: () => {}, stderr: () => {} });
  say("code");
  const res = await fetch(new URL("./hckgpt_py.zip?v=6da5d6194a", import.meta.url));
  if (!res.ok) throw new Error("code_" + res.status);
  py.unpackArchive(new Uint8Array(await res.arrayBuffer()), "zip", { extractDir: "/home/pyodide/app" });
  py.runPython("import sys; sys.path.insert(0, '/home/pyodide/app')");
  say("pc");
  mod = py.pyimport("hckgpt_webdemo");
  mod.start(lang || "en");
  say("ready", { pc: JSON.parse(mod.pc(lang || "en")) });
}

onmessage = async (e) => {
  const m = e.data || {};
  if (m.kind === "start") {
    ready = ready || boot(m.lang).catch((err) => { say("error", { detail: String((err && err.message) || err).slice(0, 120) }); throw err; });
    return;
  }
  try {
    await ready;
    if (m.kind === "pc") return postMessage({ id: m.id, out: JSON.parse(mod.pc(m.lang || "en")) });
    postMessage({ id: m.id, out: JSON.parse(mod.ask(String(m.q || "").slice(0, 300), m.lang || "en")) });
  } catch (err) {
    postMessage({ id: m.id, out: { lines: [{ k: "text", p: [["t", "…"]] }], chips: [] } });
  }
};
