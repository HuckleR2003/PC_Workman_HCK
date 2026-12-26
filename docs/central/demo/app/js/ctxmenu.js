// Right-click menus. contextMenu(x, y, items): items are {label, run, danger, disabled, title, icon, key, sub: [items]},
// "-" for a line or {head: "text"} for a small title. A {sub} item opens a second menu beside it.
// Closes on a click elsewhere, Escape, resizing or moving to another page. Keyboard: arrows, Enter,
// Right opens a submenu, Left or Escape closes it.
//
// The page-wide menu (right-click anywhere in the page, Shift+F10 or the menu key) is built from providers:
// a page or a dashboard adds one with addCtx({ find(target) }) and find answers, for what was clicked,
//   { title, actions: [items] }   the thing under the mouse (a card, a widget, a PC)
//   { page: [items] }             actions for the whole page (Move sections, Reset to default)
//   { create: { widget, note } }  what "Create > Widget here" and "Note" do on this page
// Whatever no provider answers falls back to the general "Create" list below.
import { t } from "./i18n.js";
import { go } from "./nav.js";
import { store } from "./store.js";

let open = [];

export function closeMenu() { open.forEach((m) => m.remove()); open = []; }

function build(items, level) {
  const el = document.createElement("div");
  el.className = "ctx" + (level ? " ctx-sub" : "");
  el.setAttribute("role", "menu");
  el.innerHTML = items.map((it, i) => it === "-" ? "<hr>"
    : it.head ? `<div class="ctx-h">${it.head}</div>`
    : `<button type="button" role="menuitem" data-i="${i}" class="${it.danger ? "danger" : ""}${it.sub ? " has-sub" : ""}" ${it.disabled ? "disabled" : ""}
        ${it.sub ? 'aria-haspopup="menu" aria-expanded="false"' : ""} ${it.title ? `title="${it.title.replace(/"/g, "&quot;")}"` : ""}>${it.icon ? `<span class="ctx-i" aria-hidden="true">${it.icon}</span>` : ""}<span class="ctx-l">${it.label}</span>${it.key ? `<kbd>${it.key}</kbd>` : ""}${it.sub ? '<span class="ctx-arr" aria-hidden="true">›</span>' : ""}</button>`).join("");
  document.body.append(el);
  const buttons = () => [...el.querySelectorAll("button:not([disabled])")];
  const closeAfter = () => {
    open.slice(level + 1).forEach((m) => m.remove());
    open = open.slice(0, level + 1);
    el.querySelectorAll("[aria-expanded]").forEach((x) => x.setAttribute("aria-expanded", "false"));
  };
  const openSub = (b, focus) => {
    const it = items[+b.dataset.i];
    if (!it.sub) return;
    closeAfter();
    b.setAttribute("aria-expanded", "true");
    const sub = build(it.sub, level + 1), r = b.getBoundingClientRect(), sr = sub.getBoundingClientRect();
    const right = r.right + sr.width + 6 < innerWidth;
    sub.style.left = (right ? r.right + 2 : Math.max(4, r.left - sr.width - 2)) + "px";
    sub.style.top = Math.max(4, Math.min(r.top - 5, innerHeight - sr.height - 6)) + "px";
    sub.parent = b;
    if (focus) sub.querySelector("button:not([disabled])")?.focus();
  };
  el.querySelectorAll("button").forEach((b) => {
    const it = items[+b.dataset.i];
    b.addEventListener("click", () => { if (it.sub) return openSub(b, true); closeMenu(); it.run?.(); });
    b.addEventListener("pointerenter", () => { if (it.sub) openSub(b, false); else if (open.length > level + 1) closeAfter(); });
  });
  el.addEventListener("keydown", (e) => {
    const bs = buttons(), i = bs.indexOf(document.activeElement);
    if (e.key === "ArrowDown") { e.preventDefault(); bs[(i + 1) % bs.length]?.focus(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); bs[(i - 1 + bs.length) % bs.length]?.focus(); }
    else if (e.key === "Home") { e.preventDefault(); bs[0]?.focus(); }
    else if (e.key === "End") { e.preventDefault(); bs[bs.length - 1]?.focus(); }
    else if (e.key === "ArrowRight" && document.activeElement?.classList.contains("has-sub")) { e.preventDefault(); openSub(document.activeElement, true); }
    else if ((e.key === "ArrowLeft" || e.key === "Escape") && level) {
      e.preventDefault(); e.stopPropagation();
      const p = el.parent; el.remove(); open = open.slice(0, level); p?.setAttribute("aria-expanded", "false"); p?.focus();
    }
  });
  open.push(el);
  return el;
}

export function contextMenu(x, y, items) {
  closeMenu();
  const el = build(items, 0);
  const r = el.getBoundingClientRect();
  el.style.left = Math.max(4, Math.min(x, innerWidth - r.width - 6)) + "px";
  el.style.top = Math.max(4, Math.min(y, innerHeight - r.height - 6)) + "px";
  el.querySelector("button:not([disabled])")?.focus();
  return el;
}

// ---- the page-wide menu
const providers = [];
export function addCtx(p) { providers.unshift(p); return () => { const i = providers.indexOf(p); if (i >= 0) providers.splice(i, 1); }; }

const PLUS = '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>';

// A dashboard of the user's own to put a new widget on, when the page has no grid of its own.
function ownDashboard() { const m = store.dashboards?.mine || []; return m.find((d) => d.place !== "sidebar") || m[0]; }

function createItems(create, readOnly) {
  const d = ownDashboard();
  const onDash = (pick) => d ? () => go(`#/dashboards?d=${encodeURIComponent(d.id)}&arrange=1&add=1${pick ? "&pick=" + pick : ""}`) : () => go("#/dashboards?edit=new");
  const where = d ? t("cxOnDash", { name: d.name }) : t("cxNoDash");
  const rows = [
    { label: t("cxDash"), run: () => go("#/dashboards?edit=new") },
    { label: t("cxWidget"), run: create.widget || onDash(""), title: create.widget ? "" : where },
    { label: t("cxNote"), run: create.note || onDash("note"), title: create.note ? "" : where },
    "-",
    { label: t("cxCat"), run: () => go("#/dashboards?edit=new&place=sidebar") },
    { label: t("cxReport"), run: () => go("#/reports?view=mgmt") },
    { label: t("cxRoom"), run: () => { go("#/central?sec=rooms"); setTimeout(() => document.getElementById("newRoom")?.focus(), 500); } },
    { label: t("cxRule"), run: () => go("#/central?sec=alerts") },
  ];
  return readOnly ? rows.map((r) => (r === "-" ? r : { ...r, disabled: true, title: t("cxViewer") })) : rows;
}

export function pageMenu(target, x, y) {
  let item = null, create = {};
  const page = [];
  for (const p of providers) {
    const r = p.find(target);
    if (!r) continue;
    if (!item && r.actions) item = r;
    if (r.page) page.push(...r.page);
    if (r.create) create = { ...r.create, ...create };
  }
  const readOnly = store.status?.acting?.role === "viewer";
  const items = [];
  if (item) items.push({ head: item.title }, ...item.actions, "-");
  items.push({ label: t("cxCreate"), icon: PLUS, sub: createItems(create, readOnly) });
  if (page.length) items.push("-", ...page);
  return contextMenu(x, y, items);
}

function skip(target) {
  return !target.closest?.("#content") || target.closest("input, textarea, select, [contenteditable], .focus-veil, .ctx");
}

addEventListener("contextmenu", (e) => {
  if (e.defaultPrevented || skip(e.target) || String(getSelection() || "").trim()) return;
  e.preventDefault();
  pageMenu(e.target, e.clientX, e.clientY);
});
addEventListener("keydown", (e) => {
  if (!(e.key === "ContextMenu" || (e.shiftKey && e.key === "F10"))) return;
  const el = document.activeElement;
  if (!el || skip(el) || open.length) return;
  e.preventDefault();
  const r = el.getBoundingClientRect();
  pageMenu(el, r.left + Math.min(24, r.width / 2), r.top + Math.min(24, r.height / 2));
});
addEventListener("mousedown", (e) => { if (open.length && !open.some((m) => m.contains(e.target))) closeMenu(); }, true);
addEventListener("keydown", (e) => { if (e.key === "Escape" && open.length === 1) closeMenu(); });
addEventListener("resize", closeMenu);
addEventListener("hashchange", closeMenu);
