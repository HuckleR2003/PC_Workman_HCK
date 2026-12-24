// The focus window: one thing shown big over the page (a widget, a template preview, the map).
// Reusable: openFocus({ title, sub, actions, mount(body) -> cleanup }).
// It closes with Esc, its own Back button, Alt+Left, the mouse back button and the browser's Back:
// opening it adds one step to the browser history, so Back closes the window instead of leaving the page.
import { t } from "./i18n.js";

let cur = null;

const BACK = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5M11 6l-6 6 6 6"/></svg>';

export function focusOpen() { return !!cur; }

export function openFocus({ title, sub = "", actions = "", mount, onClose, wide = false }) {
  closeFocus(false);
  const prev = document.activeElement;
  const el = document.createElement("div");
  el.className = "focus-veil";
  el.innerHTML = `<div class="focus-win ${wide ? "wide" : ""}" role="dialog" aria-modal="true" aria-labelledby="focusTitle">
      <div class="focus-h"><button class="backbtn focus-back" id="focusBack" title="${t("back")} (Esc)">${BACK}<span><b>${t("back")}</b><small>${t("fcClose")}</small></span></button>
        <div class="focus-t"><h2 id="focusTitle"></h2><span class="mini" id="focusSub"></span></div>
        <div class="focus-act">${actions}</div><kbd class="focus-kbd">Esc</kbd></div>
      <div class="focus-b" id="focusBody"></div></div>`;
  el.querySelector("#focusTitle").textContent = title;
  el.querySelector("#focusSub").textContent = sub;
  document.body.appendChild(el);
  const body = el.querySelector("#focusBody");
  const state = { el, prev, onClose, cleanup: null, pushed: false };
  cur = state;
  history.pushState({ pcwFocus: 1 }, "", location.hash);
  state.pushed = true;
  el.addEventListener("mousedown", (e) => { if (e.target === el) closeFocus(); });
  el.querySelector("#focusBack").onclick = () => closeFocus();
  try { state.cleanup = mount ? mount(body, el) : null; } catch (e) { body.textContent = String(e); }
  el.querySelector("#focusBack").focus();
  return { el, body, close: () => closeFocus() };
}

// fromHistory: the browser already took the step back (popstate), so do not take another one.
export function closeFocus(viaHistory = true, fromHistory = false) {
  const s = cur;
  if (!s) return;
  cur = null;
  try { s.cleanup && s.cleanup(); } catch { /* the page may be gone */ }
  s.el.remove();
  if (s.pushed && !fromHistory && viaHistory && history.state && history.state.pcwFocus) history.back();
  s.onClose && s.onClose();
  if (s.prev && document.contains(s.prev)) s.prev.focus();
}

// Capture phase: these run before the page's own Back (Alt+Left, mouse button 3) and Esc handlers.
window.addEventListener("keydown", (e) => {
  if (!cur) return;
  if (e.key === "Escape" || (e.altKey && e.key === "ArrowLeft")) { e.preventDefault(); e.stopImmediatePropagation(); closeFocus(); }
  if (e.key === "Tab") {                  // keep the keyboard inside the window
    const f = [...cur.el.querySelectorAll("button, a[href], input, select, textarea, [tabindex]:not([tabindex='-1'])")].filter((x) => !x.disabled && x.offsetParent);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }
}, true);
window.addEventListener("mouseup", (e) => { if (cur && e.button === 3) { e.preventDefault(); e.stopImmediatePropagation(); closeFocus(); } }, true);
window.addEventListener("popstate", () => { if (cur) closeFocus(false, true); });
window.addEventListener("hashchange", () => { if (cur) closeFocus(false, true); });
