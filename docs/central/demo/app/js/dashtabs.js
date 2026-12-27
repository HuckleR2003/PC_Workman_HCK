// Tabs inside a dashboard: Overview, Performance, Hardware, Info, plus your own.
// Each tab is its own grid (Move, dots, + Widget and Create work per tab). In your own dashboards tabs
// can be added, renamed, moved and deleted; Overview (the dashboard's own layout) can be renamed and
// moved but not deleted. Built-in dashboards keep their four tabs; each can still be arranged.
// The chosen tab is in the address (&tab=perf), and so is a running slideshow (&show=20).
import { t } from "./i18n.js";
import { api, setDashboards } from "./store.js";
import { esc, toast } from "./shell.js";
import { closeFocus, openFocus } from "./focus.js";
import { SLIDE_SECONDS } from "./rotate.js";

export const MAX_TABS = 8;
export const tabName = (tb) => tb.name || t("tab_" + tb.kind);

// what the server keeps: a tab's own layout only when someone changed it (otherwise it follows the default)
export function packTabs(tabs) {
  return (tabs || []).map((x) => ({ id: x.id, kind: x.kind, name: x.name || "",
    ...(x.kind !== "main" && (x.own || x.arranged || x.kind === "custom") && x.layout ? { layout: { v: 2, vars: x.layout.vars, items: x.layout.items } } : {}) }));
}

export function tabsHtml(def, cur, show, calm, all) {
  const mine = !def.preset;
  return `<div class="db-tabs">
    <div class="dt-list" role="tablist" aria-label="${t("tabsLabel")}">${def.tabs.map((x) => `<button type="button" role="tab" class="dt ${x.id === cur ? "on" : ""}" data-tab="${x.id}"
        aria-selected="${x.id === cur}" tabindex="${x.id === cur ? 0 : -1}">${esc(tabName(x))}</button>`).join("")}
      ${mine ? `<button type="button" class="dt dt-tool" id="dtAdd" title="${t("tabAddT")}" aria-label="${t("tabAddT")}" ${def.tabs.length >= MAX_TABS ? "disabled" : ""}>+</button>
        <button type="button" class="dt dt-tool" id="dtMore" aria-haspopup="menu" title="${t("tabMenuT")}" aria-label="${t("tabMenuT")}">⋯</button>` : ""}</div>
    <div class="dt-show">${show ? `<label class="dt-calm" title="${t("slideCalmT")}"><input type="checkbox" id="dtCalm" ${calm ? "checked" : ""}>${t("slideCalm")}</label><label class="dt-calm" title="${t("slideAllT")}"><input type="checkbox" id="dtAll" ${all ? "checked" : ""}>${t("slideAll")}</label><select id="dtSecs" aria-label="${t("slideSecs")}">${SLIDE_SECONDS.map((s) => `<option value="${s}" ${s === show ? "selected" : ""}>${t("slideEvery", { s })}</option>`).join("")}</select>` : ""}
      <button type="button" class="btn sm ${show ? "primary" : ""}" id="dtShow" aria-pressed="${!!show}" title="${t("slideT")}">${show ? t("slideStop") : t("slide")}</button></div></div>`;
}

async function saveTabs(def, tabs, okMsg) {
  const body = { id: def.id, rev: def.rev, name: def.name, select: def.select, place: def.place, icon: def.icon, review: def.review,
    layout: { v: 2, vars: def.mainLayout.vars, items: def.mainLayout.items }, tabs: packTabs(tabs) };
  const r = await api("/api/dashboards/save", body);
  if (r.status === 409) { toast(t("bErr_changed_elsewhere")); setDashboards(r.data); return false; }
  if (!r.ok) { toast(t("bErr_" + (r.data?.error || "generic"))); return false; }
  setDashboards(r.data);
  if (okMsg) toast(okMsg);
  return true;
}

// The dialog closes with a step back in history, which lands after a short while and brings back
// the address from before it opened. Open the new tab only once that step has landed.
function closeThenOpen(id, go) {
  if (!history.state?.pcwFocus) { closeFocus(); go(id); return; }
  window.addEventListener("popstate", () => setTimeout(() => {
    const [path, query = ""] = location.hash.split("?");
    const q = new URLSearchParams(query);
    q.set("tab", id);
    location.replace(`${path}?${q}`);
  }, 0), { once: true });
  closeFocus();
}

// "+": a new tab, empty or started from one of the ready ones
export function addTab(def, go) {
  openFocus({
    title: t("tabAddTitle"), sub: def.name,
    mount(body) {
      body.innerHTML = `<form class="dt-form" id="dtForm"><label><span>${t("tabName")}</span><input id="dtName" maxlength="24" required placeholder="${esc(t("tabNamePh"))}"></label>
        <fieldset><legend>${t("tabStart")}</legend>${["custom", "perf", "hw", "info", "prob", "hist"].map((k, i) => `<label class="dt-opt"><input type="radio" name="dtKind" value="${k}" ${i ? "" : "checked"}>
          <b>${t("tabStart_" + k)}</b><small>${t("tabStart_" + k + "_d")}</small></label>`).join("")}</fieldset>
        <p class="mini" id="dtMsg" role="status"></p><div class="dt-row"><button class="btn primary">${t("tabAddGo")}</button></div></form>`;
      const nameEl = body.querySelector("#dtName");
      nameEl.focus();
      body.querySelectorAll("[name=dtKind]").forEach((r) => (r.onchange = () => { if (!nameEl.dataset.typed && r.value !== "custom") nameEl.value = t("tab_" + r.value); }));
      nameEl.oninput = () => (nameEl.dataset.typed = "1");
      body.querySelector("#dtForm").onsubmit = async (e) => {
        e.preventDefault();
        const kind = body.querySelector("[name=dtKind]:checked").value, name = nameEl.value.trim();
        if (!name) { body.querySelector("#dtMsg").textContent = t("bErr_bad_tab_name"); return; }
        const taken = new Set(def.tabs.map((x) => x.id));
        let id = (kind === "custom" ? "t" : kind), n = 2;
        while (taken.has(id)) id = (kind === "custom" ? "t" : kind) + n++;
        const tab = { id, kind: kind === "custom" ? "custom" : kind, name, own: kind === "custom",
          layout: kind === "custom" ? { v: 2, vars: def.mainLayout.vars, items: [] } : null };
        if (await saveTabs(def, [...def.tabs, tab], t("tabAdded", { name }))) closeThenOpen(id, go);
      };
    },
  });
}

// "⋯": rename, move, back to the starting layout, delete
export function tabMenu(def, cur, btn, go) {
  document.querySelector(".gl-menu")?.remove();
  const i = def.tabs.findIndex((x) => x.id === cur), tab = def.tabs[i];
  const m = document.createElement("div");
  m.className = "gl-menu"; m.setAttribute("role", "menu");
  const rows = [["rename", t("tabRename")], ["left", t("tabLeft"), i === 0], ["right", t("tabRight"), i === def.tabs.length - 1],
    ...(["perf", "hw", "info", "prob", "hist"].includes(tab.kind) ? [["reset", t("tabReset"), !tab.own]] : []), ["del", t("tabDelete"), tab.kind === "main"]];
  m.innerHTML = `<p class="mini gl-mh">${esc(tabName(tab))}</p>` + rows.map(([k, l, off]) => `<button type="button" role="menuitem" data-m="${k}" ${off ? "disabled" : ""}>${l}</button>`).join("")
    + (tab.kind === "main" ? `<p class="mini">${t("tabMainNote")}</p>` : "");
  document.body.appendChild(m);
  const r = btn.getBoundingClientRect();
  m.style.top = `${r.bottom + window.scrollY + 4}px`;
  m.style.left = `${Math.min(r.left, window.innerWidth - m.offsetWidth - 8) + window.scrollX}px`;
  m.querySelector("button:not([disabled])")?.focus();
  const close = () => { m.remove(); document.removeEventListener("pointerdown", out, true); document.removeEventListener("keydown", key, true); };
  const out = (e) => { if (!m.contains(e.target)) close(); };
  const key = (e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); btn.focus(); } };
  document.addEventListener("pointerdown", out, true);
  document.addEventListener("keydown", key, true);
  m.querySelectorAll("[data-m]").forEach((b) => (b.onclick = async () => {
    close();
    const tabs = def.tabs.map((x) => ({ ...x }));
    const k = b.dataset.m;
    if (k === "rename") return renameTab(def, tab);
    if (k === "left" || k === "right") {
      const j = i + (k === "left" ? -1 : 1);
      [tabs[i], tabs[j]] = [tabs[j], tabs[i]];
      await saveTabs(def, tabs, t("tabMoved", { name: tabName(tab) }));
      return;
    }
    if (k === "reset") {
      tabs[i] = { ...tabs[i], own: false, arranged: false, layout: null };
      await saveTabs(def, tabs, t("tabResetDone", { name: tabName(tab) }));
      return;
    }
    if (k === "del") {
      if (!confirm(t("tabDeleteQ", { name: tabName(tab) }))) return;
      if (await saveTabs(def, tabs.filter((x) => x.id !== cur), t("tabDeleted", { name: tabName(tab) }))) go("main");
    }
  }));
}

function renameTab(def, tab) {
  openFocus({
    title: t("tabRename"), sub: tabName(tab),
    mount(body) {
      body.innerHTML = `<form class="dt-form" id="dtForm"><label><span>${t("tabName")}</span><input id="dtName" maxlength="24" value="${esc(tab.name || tabName(tab))}"></label>
        <p class="mini">${tab.kind === "custom" ? "" : t("tabRenameHint")}</p><p class="mini" id="dtMsg" role="status"></p><div class="dt-row"><button class="btn primary">${t("tabSave")}</button></div></form>`;
      const el = body.querySelector("#dtName");
      el.select();
      body.querySelector("#dtForm").onsubmit = async (e) => {
        e.preventDefault();
        let name = el.value.trim();
        if (tab.kind !== "custom" && (!name || name === t("tab_" + tab.kind))) name = "";
        if (tab.kind === "custom" && !name) { body.querySelector("#dtMsg").textContent = t("bErr_bad_tab_name"); return; }
        if (await saveTabs(def, def.tabs.map((x) => (x.id === tab.id ? { ...x, name } : x)), t("tabRenamed"))) closeFocus();
      };
    },
  });
}
