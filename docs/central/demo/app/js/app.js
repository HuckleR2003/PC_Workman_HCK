// Router. One code base, three ways to run:
//   ?win=welcome  the welcome window (stays open; its options open pages in the main window)
//   ?win=main     the main window (locked until the licence is checked and the admin signed in)
//   no ?win       one browser tab: welcome page first, then the program
// Pages: #/dashboard, #/deepmonitor, #/fleet?state=warn, ... (see routes.json).
import { initLang, lang, setLang } from "./i18n.js";
import { api, loadConfig, refreshStatus, stopPolling, store } from "./store.js";
import { renderLive } from "./shell.js";
import { installNavKeys, loadRoutes, nav, parse, record } from "./nav.js";
import { leaveWelcome, showHub, welcomeView } from "./views/welcome.js";
import { dashboardView } from "./views/dashboard.js";
import { catView, dashboardsView } from "./views/dashboards.js";
import { templatesView } from "./views/templates.js";
import { deepmonitorView } from "./views/deepmonitor.js";
import { fleetView } from "./views/fleet.js";
import { pcView } from "./views/pc.js";
import { lockNow, lockView } from "./views/lock.js";
import { wallView } from "./views/wall.js";
import { supportView } from "./views/support.js";
import { problemsView } from "./views/problems.js";
import { roomsView } from "./views/rooms.js";
import { plannedView, settingsView, testsView, viewerBlockedView } from "./views/other.js";
import { centralView } from "./views/central.js";
import { setupView } from "./views/setup.js";
import { networkView } from "./views/network.js";
import { accountView } from "./views/account.js";
import { reportsView } from "./views/reports.js";
import { sitesView } from "./views/sites.js";
import { outboxView } from "./views/outbox.js";
import { messagesView } from "./views/messages.js";
import { guidesView } from "./views/guides.js";
import { loadFeatures } from "./simbadge.js";

const ROUTES = { dashboard: dashboardView, dashboards: dashboardsView, cat: catView, templates: templatesView, deepmonitor: deepmonitorView, fleet: fleetView, pc: pcView, tests: testsView, settings: settingsView, support: supportView,
  problems: problemsView, rooms: roomsView, central: centralView, setup: setupView, network: networkView, account: accountView,
  reports: reportsView, sites: sitesView, outbox: outboxView, messages: messagesView, wall: wallView, guides: guidesView };
// A Viewer (a teacher, simulated sign-in) does not open the pages that change Central.
const VIEWER_BLOCKED = new Set(["central", "network", "tests", "setup", "templates", "guides"]);
const UNLOCKED = new Set(["support", "wall"]);   // "wall": the wall display keeps showing states while Central is locked   // pages that work before the licence: "I cannot activate" needs an answer
let cleanup = null;
let routeSeq = 0;       // which route() call an async page belongs to
let pending = null;     // a page asked for while the main window was locked

const isOpen = (s = store.status) => !!(s && s.licence.server_live && s.signed_in);

async function route() {
  const mine = ++routeSeq;
  if (cleanup) { cleanup(); cleanup = null; }
  if (store.win === "welcome") return welcomeView(new URLSearchParams(location.search));
  const { path, params } = parse(location.hash);
  if (path === "welcome") {
    if (store.win === "main") { location.replace("#/" + nav.home); return; }
    record(location.hash); stopPolling(); return welcomeView(params);
  }
  leaveWelcome();
  if (!store.status) await refreshStatus();
  if (!nav.routes[path]) { location.replace("#/" + nav.home); return; }
  if (!isOpen() && !UNLOCKED.has(path)) {
    if (store.win === "main" || store.status.screen?.locked) { stopPolling(); pending = location.hash; cleanup = lockView(); return; }
    location.replace("#/welcome"); return;
  }
  record(location.hash);
  if (!store.config && path !== "support" && path !== "wall") await loadConfig();     // room and place names, setup state
  await loadFeatures();                               // the status registry: simulation badges read it
  const blocked = store.status?.acting && (VIEWER_BLOCKED.has(path) || (path === "dashboards" && params.get("edit")));
  const view = blocked ? (() => viewerBlockedView(path)) : ROUTES[path] || (() => plannedView(path));
  const res = view(params);
  if (res && typeof res.then === "function") {        // a page that loads first (settings): keep its cleanup
    res.then((fn) => { if (mine === routeSeq) cleanup = fn || null; else if (fn) fn(); });
  } else cleanup = res || null;
  document.querySelector(".content")?.scrollTo(0, 0);
}

// Both windows follow the shared state: lock / unlock, language, "open this page".
function watch() {
  let lastSeq = store.status.ui.seq;
  setInterval(async () => {
    const before = store.status;
    const s = await refreshStatus();
    if (!s) return;
    if (s.prefs.lang && s.prefs.lang !== lang()) { setLang(s.prefs.lang, false); route(); return; }
    if (store.win === "welcome") {
      if (before.licence.status !== s.licence.status) route();
      return;
    }
    const onSupport = UNLOCKED.has(parse(location.hash).path);
    if (isOpen(before) !== isOpen(s) && onSupport) renderLive();   // keep what the admin is typing
    else if (isOpen(before) !== isOpen(s)) {
      if (isOpen(s) && pending) { const p = pending; pending = null; location.hash === p ? route() : (location.hash = p); }
      else route();
    }
    if (s.ui.seq > lastSeq) {
      lastSeq = s.ui.seq;
      if (s.ui.route) { if (openable(s.ui.route, s)) location.hash = s.ui.route; else pending = s.ui.route; }
    }
  }, 1000);
}

// Called by the desktop layer (pywebview) to move this window at once.
const openable = (hash, s) => isOpen(s) || UNLOCKED.has(parse(hash).path);
window.pcwcOpen = (hash) => { if (openable(hash)) location.hash = hash; else pending = hash; };
window.pcwcShowHub = () => showHub();
window.addEventListener("hashchange", route);
window.addEventListener("pcwc:locked", () => route());

// Activity for the idle lock: a click, a key or a scroll tells the server (at most every 20 seconds).
// The page asking for data every two seconds is not activity.
let lastActivity = 0;
const activity = () => {
  if (!isOpen() || Date.now() - lastActivity < 20000) return;
  lastActivity = Date.now();
  api("/api/activity", {});
};
["pointerdown", "keydown", "wheel"].forEach((ev) => window.addEventListener(ev, activity, { passive: true, capture: true }));
// Lock now: Ctrl+Shift+L (the browser leaves it free)
window.addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.shiftKey && !e.altKey && (e.key === "L" || e.key === "l") && isOpen() && store.win !== "welcome") { e.preventDefault(); lockNow(); }
});

(async () => {
  await refreshStatus();
  if (!store.status) return;            // no answer at all (the web demo did not start): its loader says why
  initLang(store.status.prefs.lang, (l) => api("/api/prefs", { lang: l }));
  await loadRoutes();
  installNavKeys();
  if (store.win === "welcome") document.title = "PC Workman Central: " + (lang() === "pl" ? "Powitanie" : "Welcome");
  const start = new URLSearchParams(location.search).get("start");
  // --dev-skip-login (screenshots, tests): ?start=dashboard opens a page directly.
  if (store.status.dev_skip_login && start) history.replaceState(null, "", "#/" + start);
  else if (!store.win && !isOpen() && !store.status.screen?.locked && !UNLOCKED.has(parse(location.hash).path)) history.replaceState(null, "", "#/welcome");
  else if (store.win === "main" && !location.hash) history.replaceState(null, "", "#/" + nav.home);
  if (store.win) watch();
  await route();
  document.documentElement.classList.add("ready");     // the splash leaves now
  setTimeout(() => document.getElementById("splash")?.remove(), 300);
  if (store.status.dev_skip_login && new URLSearchParams(location.search).get("selftest")) {
    (await import("./selftest.js")).run(new URLSearchParams(location.search).get("selftest"));
  }
})();
