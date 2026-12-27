// PC Workman Central demo: the page side of the bridge.
// Central's interface asks its local server for data with fetch("/api/..."). On pcworkman.dev there
// is no server, so window.pcwDemo.fetch hands the same request to the Python code in the worker.
(function () {
  "use strict";
  var params = new URLSearchParams(location.search);
  var lang = params.get("lang") || localStorage.getItem("pcwc.lang") || ((navigator.language || "").toLowerCase().indexOf("pl") === 0 ? "pl" : "en");
  if (lang !== "pl") lang = "en";
  var TEXT = {
    en: { runtime: "Loading Python in your browser (about 13 MB, only the first time)", code: "Unpacking Central's code", school: "Building the simulated school", error: "The demo could not start in this browser.", why_net: "Python did not download. Check the connection and try again.", why_mem: "This tab ran out of memory. Close other tabs or demo windows and try again.", why_wasm: "This browser cannot run WebAssembly, which the demo needs. Try a current Chrome, Edge, Firefox or Safari.", why_worker: "This browser blocked the background worker the demo runs in. Try a current browser without strict privacy add-ons.", why_other: "Something stopped it while loading. Trying again usually helps.", detail: "Details", retry: "Try again", back: "Back to the demo page" },
    pl: { runtime: "Ładuję Pythona w Twojej przeglądarce (ok. 13 MB, tylko za pierwszym razem)", code: "Rozpakowuję kod Centrala", school: "Buduję symulowaną szkołę", error: "Demo nie uruchomiło się w tej przeglądarce.", why_net: "Python się nie pobrał. Sprawdź połączenie i spróbuj ponownie.", why_mem: "W tej karcie zabrakło pamięci. Zamknij inne karty lub okna dema i spróbuj ponownie.", why_wasm: "Ta przeglądarka nie obsługuje WebAssembly, którego demo potrzebuje. Spróbuj aktualnego Chrome, Edge, Firefoksa lub Safari.", why_worker: "Ta przeglądarka zablokowała proces w tle, w którym działa demo. Spróbuj aktualnej przeglądarki bez ostrych dodatków prywatności.", why_other: "Coś przerwało ładowanie. Ponowna próba zwykle pomaga.", detail: "Szczegóły", retry: "Spróbuj ponownie", back: "Wróć do strony dema" }
  }[lang];

  var worker = new Worker("demo-worker.mjs?v=__BRIDGE_VERSION__", { type: "module" });
  var seq = 0;
  var waiting = new Map();
  var SAFE = /^(https:\/\/pcworkman\.dev\/|mailto:)/;

  function stage(name, detail) {
    var box = document.getElementById("demoLoad");
    if (!box) return;
    if (name === "ready") { box.classList.add("gone"); setTimeout(function () { box.remove(); }, 400); return; }
    var line = box.querySelector("[data-line]");
    if (name === "error") {
      // Say why in words (the raw message stays below, for a bug report), and announce it at once.
      box.classList.add("err");
      line.setAttribute("role", "alert");
      line.textContent = TEXT.error + " " + TEXT[reason(detail)];
      if (detail) {
        var d = box.querySelector("[data-detail]") || document.createElement("small");
        d.setAttribute("data-detail", ""); d.className = "detail";
        d.textContent = TEXT.detail + ": " + String(detail).slice(0, 200);
        line.insertAdjacentElement("afterend", d);
      }
      box.querySelector("[data-actions]").hidden = false;
      return;
    }
    if (TEXT[name]) line.textContent = TEXT[name];
  }

  function reason(detail) {
    var s = String(detail || "").toLowerCase();
    if (typeof WebAssembly !== "object") return "why_wasm";
    if (s === "worker") return "why_worker";
    if (/memory|out of memory|allocation|rangeerror/.test(s)) return "why_mem";
    if (/fetch|network|load failed|failed to load|import|404|timeout|offline/.test(s)) return "why_net";
    return "why_other";
  }

  worker.onmessage = function (e) {
    var m = e.data || {};
    if (m.stage) return stage(m.stage, m.detail);
    var done = waiting.get(m.id);
    if (!done) return;
    waiting.delete(m.id);
    (m.out.open || []).forEach(function (url) { if (SAFE.test(url)) window.open(url, "_blank", "noopener"); });
    done(m.out);
  };
  worker.onerror = function (e) { stage("error", e && e.message ? e.message : "worker"); };
  worker.postMessage({ kind: "start", lang: lang });

  // Same shape as fetch's Response, as far as Central's store.js uses it.
  function fetchLike(path, opts) {
    opts = opts || {};
    return new Promise(function (resolve) {
      var id = ++seq;
      waiting.set(id, function (out) {
        resolve({ ok: out.status >= 200 && out.status < 300, status: out.status, json: function () { return Promise.resolve(out.data); } });
      });
      worker.postMessage({ id: id, method: opts.method === "POST" ? "POST" : "GET", path: String(path), body: opts.body || "" });
    });
  }

  window.pcwDemo = { fetch: fetchLike, lang: lang, text: TEXT };
  document.addEventListener("DOMContentLoaded", function () {
    var box = document.getElementById("demoLoad");
    if (!box) return;
    box.querySelector("[data-line]").textContent = TEXT.runtime;
    box.querySelector("[data-retry]").textContent = TEXT.retry;
    var back = box.querySelector("[data-back]");
    back.textContent = TEXT.back;
    back.href = lang === "pl" ? "/central/demo/index_pl.html" : "/central/demo/";
    box.querySelector("[data-retry]").addEventListener("click", function () { location.reload(); });
  });
})();
