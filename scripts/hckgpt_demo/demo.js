// hck_GPT demo: the page side. Draws the chat, sends questions to the worker, shows the answers.
// Everything stays in this tab: the worker loads files of pcworkman.dev and nothing else.
(function () {
  "use strict";
  var params = new URLSearchParams(location.search);
  var lang = params.get("lang") || ((navigator.language || "").toLowerCase().indexOf("pl") === 0 ? "pl" : "en");
  if (lang !== "pl") lang = "en";

  var T = {
    en: {
      runtime: "Loading Python in your browser: about 13.4 MB, shared with the Central demo and cached after the first visit",
      code: "Unpacking hck_GPT (__ZIP_KB__ KB)",
      pc: "Starting hck_GPT on the demo PC",
      error: "The demo could not start in this browser.",
      retry: "Try again", back: "Back to the demo page", demo: "demo",
      banner: "Demo PC: every reading here is made up and the same for everyone. In PC Workman, hck_GPT reads your own PC. What you type stays in this tab.",
      send: "Send", ph: "Ask about the demo PC…", pcTitle: "The demo PC", lately: "Lately", startup: "Starts with Windows",
      how: "The real hck_GPT code from the public repository (commit __COMMIT__), running in your browser with Pyodide. Buttons that change a PC work only in the app.",
      you: "You", app: "in the app", appTip: "This opens a page of PC Workman. In the demo there is no app to open.",
      act: "In the app this is a button. The demo cannot change anything.",
      hello: "Hi, I am hck_GPT. Here I talk about a made-up PC, the same one for everyone. Pick a question below or type your own.",
      examples: "Example questions",
      chips: ["Why did my PC turn off?", "What changed since yesterday?", "What is using my RAM?", "Is my PC ok?",
              "What starts with Windows?", "Is Fast Startup on?", "Is my disk healthy?", "What is svchost.exe?"]
    },
    pl: {
      runtime: "Ładuję Pythona w Twojej przeglądarce: ok. 13,4 MB, wspólne z demem Centrala i zapamiętane po pierwszej wizycie",
      code: "Rozpakowuję hck_GPT (__ZIP_KB__ KB)",
      pc: "Uruchamiam hck_GPT na demonstracyjnym komputerze",
      error: "Demo nie uruchomiło się w tej przeglądarce.",
      retry: "Spróbuj ponownie", back: "Wróć do strony dema", demo: "demo",
      banner: "Komputer demonstracyjny: każdy odczyt jest zmyślony i taki sam dla wszystkich. W PC Workman hck_GPT czyta Twój komputer. To, co wpiszesz, zostaje w tej karcie.",
      send: "Wyślij", ph: "Zapytaj o komputer demonstracyjny…", pcTitle: "Komputer demonstracyjny", lately: "Ostatnio", startup: "Startuje z Windows",
      how: "Prawdziwy kod hck_GPT z publicznego repozytorium (commit __COMMIT__), uruchomiony w przeglądarce przez Pyodide. Przyciski, które zmieniają komputer, działają tylko w aplikacji.",
      you: "Ty", app: "w aplikacji", appTip: "To otwiera stronę PC Workman. W demie nie ma aplikacji do otwarcia.",
      act: "W aplikacji to przycisk. Demo niczego nie zmienia.",
      hello: "Cześć, jestem hck_GPT. Tutaj opowiadam o zmyślonym komputerze, tym samym dla wszystkich. Wybierz pytanie poniżej albo wpisz własne.",
      examples: "Przykładowe pytania",
      chips: ["Dlaczego komputer się wyłączył?", "Co się zmieniło od wczoraj?", "Co zjada mi RAM?", "Jak zdrowie komputera?",
              "Co startuje z Windows?", "Czy szybkie uruchamianie jest włączone?", "Czy mój dysk jest zdrowy?", "Co to jest svchost.exe?"]
    }
  }[lang];

  var first = (params.get("q") || "").slice(0, 300);
  var worker = new Worker("demo-worker.mjs?v=__VERSION__", { type: "module" });
  var seq = 0, waiting = new Map(), busy = false;
  var SAFE = /^https:\/\/pcworkman\.dev\//;

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  function stage(name, m) {
    var box = $("load");
    if (!box) return;
    if (name === "ready") {
      box.classList.add("gone"); setTimeout(function () { box.remove(); }, 400);
      drawPC(m.pc); enable(true); $("q").focus({ preventScroll: true });
      if (first) ask(first);          // ?q= from a link on the demo page
      return;
    }
    var line = box.querySelector("[data-line]");
    if (name === "error") {
      box.classList.add("err");
      line.textContent = T.error + (m.detail ? " (" + m.detail + ")" : "");
      box.querySelector("[data-acts]").hidden = false;
      return;
    }
    if (T[name]) line.textContent = T[name];
  }

  worker.onmessage = function (e) {
    var m = e.data || {};
    if (m.stage) return stage(m.stage, m);
    var done = waiting.get(m.id);
    if (done) { waiting.delete(m.id); done(m.out); }
  };
  worker.onerror = function () { stage("error", { detail: "worker" }); };
  worker.postMessage({ kind: "start", lang: lang });

  function call(msg) {
    return new Promise(function (resolve) { var id = ++seq; waiting.set(id, resolve); msg.id = id; worker.postMessage(msg); });
  }

  function enable(on) {
    $("q").disabled = !on; $("ask").querySelector("button").disabled = !on;
    Array.prototype.forEach.call($("chips").querySelectorAll("button"), function (b) { b.disabled = !on; });
  }

  function drawPC(pc) {
    if (!pc) return;
    var dl = $("pcRows"); dl.textContent = "";
    pc.rows.forEach(function (r) { dl.appendChild(el("dt", null, r[0])); dl.appendChild(el("dd", null, r[1])); });
    var ul = $("pcEvents"); ul.textContent = "";
    pc.events.forEach(function (t) { ul.appendChild(el("li", null, t)); });
    $("pcStartup").textContent = pc.startup.join(", ");
  }

  function drawParts(box, parts) {
    parts.forEach(function (p) {
      if (p[0] === "t") box.appendChild(document.createTextNode(p[1]));
      else if (p[0] === "a" && SAFE.test(p[1])) {
        var a = el("a", "guide", p[2]); a.href = p[1]; a.target = "_blank"; a.rel = "noopener"; box.appendChild(a);
      } else if (p[0] === "a") box.appendChild(document.createTextNode(p[2]));
      else if (p[0] === "app") { var s = el("span", "inapp", p[1]); s.title = T.appTip; s.appendChild(el("small", null, " " + T.app)); box.appendChild(s); }
      else if (p[0] === "act") { var b = el("span", "act", p[1]); b.title = T.act; box.appendChild(b); }
    });
  }

  function say(who, lines) {
    var msg = el("div", "msg " + who);
    if (who === "me") msg.appendChild(el("p", null, lines));
    else lines.forEach(function (ln) {
      var p = el("p", ln.k === "text" ? null : "band " + ln.k);
      drawParts(p, ln.p);
      if (!p.textContent.trim()) p.className = "gap";
      msg.appendChild(p);
    });
    $("log").appendChild(msg);
    msg.scrollIntoView({ block: "end", behavior: "smooth" });
    return msg;
  }

  function chips(extra) {
    var box = $("chips"); box.textContent = "";
    (extra || []).concat(T.chips.map(function (c) { return [c, c]; })).slice(0, 10).forEach(function (c) {
      var b = el("button", null, c[0]); b.type = "button"; b.disabled = busy || $("q").disabled;
      b.addEventListener("click", function () { ask(c[1]); });
      box.appendChild(b);
    });
  }

  function ask(q) {
    q = (q || "").trim();
    if (!q || busy) return;
    busy = true; enable(false);
    say("me", q);
    var wait = el("div", "msg bot wait", "…"); $("log").appendChild(wait);
    call({ kind: "ask", q: q, lang: lang }).then(function (out) {
      wait.remove();
      say("bot", out.lines || []);
      busy = false; enable(true); chips(out.chips); $("q").focus({ preventScroll: true });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    document.documentElement.lang = lang;
    Array.prototype.forEach.call(document.querySelectorAll("[data-t]"), function (n) { if (T[n.dataset.t]) n.textContent = T[n.dataset.t]; });
    Array.prototype.forEach.call(document.querySelectorAll("[data-lang]"), function (a) { if (a.dataset.lang === lang) a.setAttribute("aria-current", "true"); });
    var back = document.querySelector(".back");
    if (lang === "pl") back.href = back.dataset.hrefPl;
    var box = $("load");
    box.querySelector("[data-line]").textContent = T.runtime;
    box.querySelector("[data-retry]").textContent = T.retry;
    box.querySelector("[data-back]").textContent = T.back;
    box.querySelector("[data-back]").href = back.href;
    box.querySelector("[data-retry]").addEventListener("click", function () { location.reload(); });
    if (window.matchMedia("(max-width: 820px)").matches) $("pc").querySelector("details").open = false;   // phone: the chat first
    $("q").placeholder = T.ph;
    $("chips").setAttribute("aria-label", T.examples);
    say("bot", [{ k: "text", p: [["t", T.hello]] }]);
    chips();
    enable(false);
    $("ask").addEventListener("submit", function (e) { e.preventDefault(); var v = $("q").value; $("q").value = ""; ask(v); });
  });
})();
