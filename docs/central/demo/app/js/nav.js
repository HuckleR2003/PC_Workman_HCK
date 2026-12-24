// Navigation: the Back button (a history stack per window), breadcrumbs from
// routes.json, Alt+Left / Alt+Right and the mouse side buttons.
// Rule: no page is a dead end. Back goes to the previous page; with nothing
// before it, to the page's parent; from the top, to the welcome window.
import { t } from "./i18n.js";
import { api, store } from "./store.js";

export const nav = { routes: {}, home: "dashboard", sections: {} };
const KEY = "pcwc.stack";
let stack = [];
try { stack = JSON.parse(sessionStorage.getItem(KEY) || "[]"); } catch { stack = []; }
const save = () => sessionStorage.setItem(KEY, JSON.stringify(stack.slice(-50)));

export async function loadRoutes() {
  const r = await api("/api/routes");
  if (r.ok) Object.assign(nav, { routes: r.data.routes, home: r.data.home, sections: r.data.sections });
}

export function parse(hash = location.hash) {
  const [path, q] = (hash.replace(/^#\/?/, "") || "").split("?");
  return { path: path || "", params: new URLSearchParams(q || "") };
}

// Called by the router for every page shown. A hash equal to the one before
// the current is a step back (button, keys, mouse); anything else is a step forward.
export function record(hash) {
  if (!hash) return;
  if (stack.length >= 2 && stack[stack.length - 2] === hash) stack.pop();
  else if (stack[stack.length - 1] !== hash) stack.push(hash);
  save();
}

export function go(hash) { if (location.hash !== hash) location.hash = hash; }

// Same page, other filters: change the address without a new Back step.
export function replace(hash) {
  history.replaceState(null, "", hash);
  stack[stack.length ? stack.length - 1 : 0] = hash;
  save();
  window.dispatchEvent(new HashChangeEvent("hashchange"));
}

// Same page, a filter typed or sorted in place: the address follows, the page is not drawn again.
export function replaceQuiet(hash) {
  history.replaceState(null, "", hash);
  stack[stack.length ? stack.length - 1 : 0] = hash;
  save();
}

// The part of a page below its route: a PC in Fleet Center, a dashboard, the editor.
function detailOf(path, params) {
  if (path === "fleet") return params.get("pc") || "";
  if (path === "pc") return params.get("name") || "";
  if (path === "reports") return params.get("cfg") ? t("rpCfgTitle") : params.get("view") === "mgmt" ? t("mgTitle") : "";
  if (path === "cat") return store.dashboards?.mine.find((x) => x.id === params.get("c"))?.name || "";
  if (path === "templates") return params.get("tab") === "io" ? t("ioTitle") : "";
  if (path !== "dashboards") return "";
  const e = params.get("edit");
  if (e) return t(e === "new" ? "bNewTitle" : "bEditTitle");
  const d = params.get("d");
  if (!d) return "";
  return store.dashboards?.mine.find((x) => x.id === d)?.name || t("db_" + d);
}

export function labelOf(hash) {
  const { path, params } = parse(hash);
  const r = nav.routes[path];
  if (!r) return "";
  const extra = detailOf(path, params);
  return extra ? `${t(r.label)} · ${extra}` : t(r.label);
}

// Where Back leads from here: {label, run()}.
export function backTarget() {
  if (stack.length >= 2) {
    const h = stack[stack.length - 2];
    return { label: labelOf(h) || t("welcomeTitle"), run: () => history.back() };
  }
  const { path } = parse(location.hash);
  const parent = nav.routes[path]?.parent;
  if (parent) return { label: t(nav.routes[parent].label), run: () => go("#/" + parent) };
  return { label: t("welcomeTitle"), run: openWelcome };
}

export function back() { backTarget().run(); }

// The welcome window: its own window when there is one, else this page.
export async function openWelcome() {
  const w = store.status?.ui?.windows;
  if (w === "pywebview" || w === "edge") {
    const r = await api("/api/ui/welcome", {});
    if (r.ok && r.data.ok) return;
  }
  if (store.win) { location.href = "/#/welcome?hub=1"; return; }   // no second window: the welcome page in this one
  go("#/welcome?hub=1");
}

// Breadcrumbs: Central > section > parents > page (> PC).
export function trail(hash = location.hash) {
  const { path, params } = parse(hash);
  const r = nav.routes[path];
  if (!r) return [];
  const out = [{ label: "Central", hash: "#/" + nav.home, home: true }];
  if (r.section) out.push({ label: t(nav.sections[r.section]) });
  const chain = [];
  for (let p = r.parent; p && p !== nav.home; p = nav.routes[p]?.parent) chain.unshift(p);
  for (const c of chain) out.push({ label: t(nav.routes[c].label), hash: "#/" + c });
  const extra = detailOf(path, params);
  out.push({ label: t(r.label), hash: extra ? "#/" + path : null });
  if (extra) out.push({ label: extra });
  return out;
}

export function installNavKeys() {
  window.addEventListener("keydown", (e) => {
    if (!e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.key === "ArrowLeft") { e.preventDefault(); back(); }
    if (e.key === "ArrowRight") { e.preventDefault(); history.forward(); }
  });
  // Mouse side buttons (3 = back, 4 = forward). preventDefault stops the
  // browser doing the same step a second time.
  window.addEventListener("mousedown", (e) => { if (e.button === 3 || e.button === 4) e.preventDefault(); });
  window.addEventListener("mouseup", (e) => {
    if (e.button === 3) { e.preventDefault(); back(); }
    if (e.button === 4) { e.preventDefault(); history.forward(); }
  });
}

export const _stackForTests = () => [...stack];
export function _resetStackForTests() { stack = location.hash ? [location.hash] : []; save(); }
