// Dashboards. Built-in types for the whole fleet (Fleet quality is the default)
// and the admin's own dashboards: a group of PCs plus an ordered list of widgets.
//   #/dashboards               the default, with the large type tiles on top
//   #/dashboards?d=performance a built-in type (the tiles shrink to a small row)
//   #/dashboards?d=office      one of my dashboards (&del=1 asks to delete it, &arrange=1 opens it for arranging,
//                              &vroom= &vtag= &vrange= the dashboard's variables)
//   #/dashboards?edit=new|id   the editor (&copy=preset, &dup=mine, &tpl=template, &page=built-in page: a copy)
//   #/cat?c=lab                one of my dashboards shown as its own sidebar category
// Definitions come from the server (dashboards.json), so the program window and
// the web page show the same dashboards.
import { reasonText, roomName, shortText, stateLabel, t } from "../i18n.js";
import { api, loadDashboards, onDashboards, onFleet, setDashboards, startPolling, store } from "../store.js";
import { CI, I, dashMenu, esc, setActions, shell, toast, updateBadges } from "../shell.js";
import { Honeycomb } from "../honeycomb.js";
import { back, replace, replaceQuiet } from "../nav.js";
import { addTab, packTabs, tabMenu, tabsHtml } from "../dashtabs.js";
import { SLIDE_SECONDS, rotator } from "../rotate.js";
import { hardwareFor } from "../hwwidgets.js";
import { openFocus } from "../focus.js";
import { dupHref, exportItems } from "../catalog.js";
import { loadReviews, statusOf } from "../review.js";
import { tipHtml } from "./dashboard.js";
import { help } from "../help.js";
import { when } from "../when.js";
import { mountGrid } from "../dashgrid.js";
import { bottom } from "../gridlayout.js";
import { SXI } from "../sections.js";
import { groupSeries, lineChart, liveStats } from "../chartkit.js";

const ICON = { quality: I.honey, pulse: I.pulse, temp: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M10 4a2 2 0 014 0v9.5a4 4 0 11-4 0z"/><path d="M12 10v6"/></svg>', alert: I.alert, clock: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3.5 2"/></svg>' };
const SPAN = { quality: 4, status: 4, trend: 4, problems: 6, honeycomb: 6, cpu: 6, gpu: 6, ram: 6, temp: 6, uptime: 6, table: 12 };
const METRIC = { cpu: [0, "cpu", "var(--cpu)", "%"], ram: [1, "ram", "var(--ram)", "%"], temp: [2, "cpu_temp", "#f87171", " °C"], gpu: [3, "gpu", "var(--gpu)", "%"] };
const ORDER = { crit: 0, warn: 1, ok: 2, grey: 3 };

export function catView(params) { return dashboardsView(params, true); }

export function dashboardsView(params, asCat = false) {
  if (!asCat && params.get("edit")) return builderView(params.get("edit"), params);
  const did = (asCat ? params.get("c") : params.get("d")) || "";
  const content = shell(asCat ? "cat" : "dash", "", asCat ? t("myCategories") : t("dashboards"));
  content.innerHTML = `<div class="dbs"><div id="types"></div><div id="dbHead"></div><div id="dbRot"></div><div id="dbVars"></div><div class="db-grid" id="grid"></div></div>`;
  let built = "", grid = null, def = null, full = null, rot = null;
  let tabId = params.get("tab") || "main";
  let show = SLIDE_SECONDS.includes(Number(params.get("show"))) ? Number(params.get("show")) : 0;
  let calm = params.get("calm") === "1";
  let all = params.get("all") === "1";          // after the last tab the slideshow goes on to the next dashboard        // the slideshow skips tabs with nothing that needs attention
  let dots = {};                                // tab id -> "warn" | "crit" | "": the dot on the tab
  const offD = onDashboards(draw);
  const offF = onFleet(() => def && refresh());
  if (!store.dashboards) loadDashboards();
  startPolling();

  function draw(ds) {
    const preset = !asCat && ds.presets.find((p) => p.id === (did || "quality"));
    const mine = !preset && ds.mine.find((d) => d.id === did);
    if (!preset && !mine) { replace(asCat ? "#/templates" : "#/dashboards"); return; }   // deleted or unknown: back to the list
    if (mine && (mine.place === "sidebar") !== asCat) { replace(mine.place === "sidebar" ? `#/cat?c=${did}` : `#/dashboards?d=${did}`); return; }
    full = preset ? { ...preset, name: t("db_" + preset.id), preset: true } : mine;
    full.tabs = full.tabs || [{ id: "main", kind: "main", name: "", own: true, layout: full.layout }];
    const tb = full.tabs.find((x) => x.id === tabId) || full.tabs[0];
    tabId = tb.id;
    // the grid of the chosen tab: the same dashboard (its group, its name) with this tab's layout
    def = { ...full, tab: tb.id, tabKind: tb.kind, mainLayout: full.layout, layout: tb.layout, arranged: tb.kind === "main" ? full.arranged : !!tb.arranged };
    const h1 = document.querySelector(".header h1");
    if (h1) h1.textContent = did ? def.name : t("dashboards");
    document.getElementById("types").innerHTML = asCat ? "" : did ? smallTypes(ds, did) : bigTypes(ds) + trashHtml(ds);
    document.querySelectorAll("#types [data-restore]").forEach((b) => (b.onclick = async () => {
      const r = await api("/api/dashboards/restore", { key: b.dataset.restore });
      if (r.ok) { setDashboards(r.data); location.hash = `#/dashboards?d=${r.data.dashboard.id}`; }
      else b.closest("li").querySelector(".mini").textContent = t("bErr_" + r.data.error);
    }));
    document.getElementById("dbHead").innerHTML = headHtml(def, did, asCat).replace("<!--tabs-->", tabsHtml(full, tabId, show, calm, all));
    wireTabs();
    paintDots();
    if (grid?.editing()) return;          // arranging: the page keeps its own unsaved layout until Save or Cancel
    const arrange = () => { stopShow(); grid?.edit(); };
    const restore = () => actions(def, false, asCat, arrange);
    actions(def, params.get("del") === "1", asCat, arrange);
    const key = def.id + ":" + tabId + ":" + JSON.stringify(def.layout) + ":" + (def.pcs || []).join(",");
    if (key !== built) {
      grid?.destroy();
      const g = document.getElementById("grid");
      g.replaceChildren();
      grid = mountGrid(g, document.getElementById("dbVars"), def, { params, asCat, restoreActions: restore });
      built = key;
    }
    if (store.fleet) refresh();
  }

  function refresh() {
    const f = store.fleet;
    updateBadges();
    const ms = groupOf(def, f);
    grid?.refresh(f);
    statNumbers(f);
    paintDots();
    const cnt = document.getElementById("dbCount");
    if (cnt) cnt.textContent = t("inGroup", { n: ms.length });
  }

  // ---- tabs and the slideshow
  function setUrl() {
    const q = new URLSearchParams(location.hash.split("?")[1] || "");
    if (tabId === "main") q.delete("tab"); else q.set("tab", tabId);
    if (show) q.set("show", show); else q.delete("show");
    if (show && calm) q.set("calm", "1"); else q.delete("calm");
    if (show && all) q.set("all", "1"); else q.delete("all");
    replaceQuiet(`${location.hash.split("?")[0]}?${q}`);
  }
  function go(id) {
    if (grid?.editing()) { toast(t("tabBusy")); return; }
    tabId = id;
    setUrl();
    if (store.dashboards) draw(store.dashboards);
    rot?.restart();
    document.querySelector(`#dbHead [data-tab="${id}"]`)?.focus({ preventScroll: true });
  }
  function wireTabs() {
    const head = document.getElementById("dbHead");
    head.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => go(b.dataset.tab)));
    head.querySelector(".dt-list")?.addEventListener("keydown", (e) => {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key) || !e.target.dataset.tab) return;
      e.preventDefault();
      const ids = full.tabs.map((x) => x.id), i = ids.indexOf(tabId);
      go(ids[e.key === "Home" ? 0 : e.key === "End" ? ids.length - 1 : (i + (e.key === "ArrowLeft" ? ids.length - 1 : 1)) % ids.length]);
    });
    head.querySelector("#dtAdd")?.addEventListener("click", () => addTab(def, go));
    head.querySelector("#dtMore")?.addEventListener("click", (e) => tabMenu(def, tabId, e.currentTarget, go));
    head.querySelector("#dtShow").onclick = () => (show ? stopShow() : startShow(20));
    head.querySelector("#dtSecs")?.addEventListener("change", (e) => startShow(Number(e.target.value)));
    head.querySelector("#dtCalm")?.addEventListener("change", (e) => { calm = e.target.checked; setUrl(); });
    head.querySelector("#dtAll")?.addEventListener("change", (e) => { all = e.target.checked; setUrl(); });
  }
  // a dot on a tab when something in it needs attention: red or amber PCs (Overview), hot processors or a SMART
  // warning (Hardware), PCs outdated next to the rest (Performance), Windows without updates (Info)
  function tabDots() {
    const f = store.fleet, out = {};
    if (!f || !full) return out;
    const ms = groupOf(full, f).filter((m) => m.paired && !m.outside_plan);
    const lvl = (a) => (a.includes("crit") ? "crit" : a.includes("warn") ? "warn" : "");
    const hw = ms.length ? hardwareFor(ms.map((m) => m.name), () => paintDots()) : null;
    for (const x of full.tabs) {
      out[x.id] = x.kind === "main" ? lvl(ms.map((m) => m.state))
        : x.kind === "hw" ? lvl([...ms.flatMap((m) => [m.categories.temp, ...m.issues.filter((i) => i.code === "smart_reallocated").map((i) => i.state)]),
                                 ...(hw && Object.values(hw.pcs).some((d) => d?.fans.some((f) => f.stopped)) ? ["crit"] : [])])
        : x.kind === "perf" ? (hw && Object.values(hw.rating).some((r) => r.outdated) ? "warn" : "")
        : x.kind === "info" ? (hw && Object.values(hw.pcs).some((d) => d && d.os_ended) ? "warn" : "")
        : x.kind === "prob" ? lvl(ms.flatMap((m) => m.issues.map((i) => i.state))) : "";
    }
    return out;
  }
  function paintDots() {
    dots = tabDots();
    document.querySelectorAll("#dbHead [data-tab]").forEach((b) => {
      const d = dots[b.dataset.tab] || "";
      if (b.dataset.dot === d) return;
      b.dataset.dot = d;
      if (d) b.setAttribute("aria-description", t("tabDot_" + d)); else b.removeAttribute("aria-description");
      b.title = d ? `${b.textContent.trim()}: ${t("tabDot_" + d)}` : "";
    });
  }
  function startShow(secs) {
    if (grid?.editing()) { toast(t("tabBusy")); return; }
    rot?.stop();
    show = secs;
    const ids = () => full.tabs.map((x) => x.id);
    rot = rotator({ host: document.getElementById("dbRot"), seconds: secs, next: () => {
      const l = ids(), busy = l.filter((id) => dots[id]), use = calm && busy.length ? busy : l;
      const at = use.indexOf(tabId);
      if (all && at === use.length - 1) return nextDashboard();
      go(use[(at + 1) % use.length] ?? use[0]);
    } });
    setUrl();
    if (store.dashboards) draw(store.dashboards);
  }
  // the next dashboard in the menu's order (built-in, then your own), its first tab, the show going on
  function nextDashboard() {
    const d = store.dashboards, order = [...(d?.presets || []).map((p) => p.id), ...(d?.mine || []).map((m) => m.id)];
    const nxt = order[(order.indexOf(full.id) + 1) % order.length];
    if (!nxt || nxt === full.id) { go(full.tabs[0].id); return; }
    const q = new URLSearchParams({ d: nxt, show: String(show), all: "1", ...(calm ? { calm: "1" } : {}) });
    location.hash = `#/dashboards?${q}`;
  }
  function stopShow() {
    if (!show && !rot) return;
    rot?.stop(); rot = null; show = 0;
    setUrl();
    if (store.dashboards) draw(store.dashboards);
  }
  const gridEl = document.getElementById("grid");
  const hoverOn = () => rot?.hover(true), hoverOff = () => rot?.hover(false);
  gridEl.addEventListener("pointerenter", hoverOn);
  gridEl.addEventListener("pointerleave", hoverOff);
  const onKey = (e) => { if (e.key === "Escape" && show && !grid?.editing() && !document.querySelector(".focus-veil")) stopShow(); };
  document.addEventListener("keydown", onKey);
  if (show) setTimeout(() => show && !rot && startShow(show), 0);

  return () => { offD(); offF(); grid?.destroy(); rot?.stop(); document.removeEventListener("keydown", onKey); };
}

export function groupOf(def, f = store.fleet) {
  if (!f) return [];
  if (def.preset || !def.pcs) return f.machines;
  const names = new Set(def.pcs);
  return f.machines.filter((m) => names.has(m.name));
}

// One widget big in the focus window. It keeps updating while open.
export function focusWidget(type, def) {
  openFocus({
    title: t("w_" + type), sub: def.preset ? def.name : `${def.name} · ${t("inGroup", { n: groupOf(def).length })}`,
    mount(body) {
      body.classList.add("db-grid", "focus-grid");
      const w = makeWidget(type, 12, def);
      w.el.querySelector(".w-exp")?.remove();
      body.appendChild(w.el);
      const draw = (f) => w.update(groupOf(def, f), f);
      if (store.fleet) draw(store.fleet);
      const off = onFleet(draw);
      return () => { off(); w.destroy && w.destroy(); };
    },
  });
}

// ------------------------------------------------------------- top rows
function bigTypes(ds) {
  const mine = ds.mine.filter((d) => d.place !== "sidebar").map((d) => `<a class="db-mine" href="#/dashboards?d=${d.id}" data-dash="${d.id}">
      <b>${esc(d.name)}</b><span class="mini">${t("inGroup", { n: d.pcs.length })}${d.example ? ` · ${t("dbExample")}` : ""}</span>
      <span class="db-minibar" data-group="${d.id}"></span></a>`).join("");
  return `<div class="db-big">${ds.presets.map((p, i) => `
      <a class="db-type ${i === 0 ? "on" : ""}" href="#/dashboards?d=${p.id}">
        <span class="ic">${ICON[p.icon]}</span>${i === 0 ? `<span class="def">${t("dbDefault")}</span>` : ""}
        <b>${t("db_" + p.id)}</b><small>${t("db_" + p.id + "_d")}</small><span class="stat num" data-stat="${p.id}"></span></a>`).join("")}
      <a class="db-type new" href="#/dashboards?edit=new"><span class="ic">${I.plus}</span><b>${t("newDashboard")}</b><small>${t("dbMakeOwn")}</small></a>
    </div>
    <div class="db-mines"><div class="db-mines-h"><h2>${t("myDashboards")}</h2><span class="mini">${t("dbMakeOwn")}</span></div>
      <div class="db-mines-row">${mine}<a class="db-mine add" href="#/dashboards?edit=new">${I.plus}<b>${t("newDashboard")}</b></a><a class="db-mine add tpl" href="#/templates">${CI.star}<b>${t("tplTitle")}</b><span class="mini">${t("tplShort")}</span></a></div></div>`;
}

// the bin: replaced and deleted dashboards wait 30 days before they go for good
function trashHtml(ds) {
  const list = ds.trash || [];
  if (!list.length) return "";
  return `<details class="card db-trash"><summary><b>${t("trTitle", { n: list.length })}</b> ${help("trash")}<span class="mini">${t("trSub")}</span></summary>
    <ul>${list.map((x) => `<li><b>${esc(x.name)}</b><span class="mini">${t("trWhy_" + x.why)} ${when(x.at)} · ${t("trLeft", { d: x.left_d })}</span>
      <button class="btn sm" data-restore="${esc(x.key)}">${t("trRestore")}</button></li>`).join("")}</ul></details>`;
}

function smallTypes(ds, did) {
  return `<div class="db-small" role="tablist">
    <a class="db-chip def" href="#/dashboards"><span class="ic">${I.grid}</span>${t("dbDefault")}</a>
    ${ds.presets.map((p) => `<a class="db-chip ${did === p.id ? "on" : ""}" href="#/dashboards?d=${p.id}"><span class="ic">${ICON[p.icon]}</span>${t("db_" + p.id)}</a>`).join("")}
    <span class="db-sep"></span>
    ${ds.mine.filter((d) => d.place !== "sidebar").map((d) => `<a class="db-chip mine ${did === d.id ? "on" : ""}" href="#/dashboards?d=${d.id}" data-dash="${d.id}">${esc(d.name)} <i>${d.pcs.length}</i></a>`).join("")}
    <a class="db-chip new" href="#/dashboards?edit=new">${I.plus}${t("newDashboard")}</a></div>`;
}

function statNumbers(f) {
  const p = f.paired, avg = (k) => p.length ? Math.round(p.reduce((s, m) => s + m[k], 0) / p.length) : 0;
  const hot = p.reduce((a, m) => (m.cpu_temp > (a?.cpu_temp ?? -1) ? m : a), null);
  const longest = p.reduce((a, m) => (m.uptime_h > (a?.uptime_h ?? -1) ? m : a), null);
  const v = { quality: `${avg("score")} / 100`, performance: `CPU ${avg("cpu")}%`, temperatures: hot ? `${hot.cpu_temp} °C · ${hot.name}` : "",
    problems: `${f.issues.length}`, availability: longest ? `${Math.floor(longest.uptime_h / 24)} d · ${longest.name}` : "" };
  document.querySelectorAll("[data-stat]").forEach((el) => (el.textContent = v[el.dataset.stat] ?? ""));
  const ds = store.dashboards;
  document.querySelectorAll("[data-group]").forEach((el) => {
    const d = ds?.mine.find((x) => x.id === el.dataset.group);
    if (!d) return;
    const set = new Set(d.pcs), ms = f.machines.filter((m) => set.has(m.name));
    el.innerHTML = stackBar(countStates(ms), ms.length);
  });
  document.querySelectorAll(".db-mine[data-dash], .db-chip[data-dash]").forEach((a) => (a.oncontextmenu = (e) => { e.preventDefault(); dashMenu(a.dataset.dash, e.clientX, e.clientY); }));
}

// --------------------------------------------------------------- header
function headHtml(def, did, asCat) {
  if (def.preset) return `<div class="db-head"><div><h2>${def.name}</h2><p class="mini">${t("db_" + def.id + "_d")} · ${t("dbIntro")}</p></div><!--tabs--></div>`;
  const how = def.how.reduce((acc, [k, v]) => { (acc[k] ||= []).push(k === "rooms" ? roomName(v) : k === "kinds" ? t("kind_" + v) : k === "tags" ? t("tag_" + v) : v); return acc; }, {});
  const chips = Object.entries(how).map(([k, vs]) => `<span class="chip how"><small>${t("sel_" + k)}</small> ${vs.length > 4 ? esc(vs.slice(0, 3).join(", ")) + ` +${vs.length - 3}` : esc(vs.join(", "))}</span>`).join("");
  return `<div class="db-head mine"><div><h2>${asCat ? `<span class="cat-ic">${CI[def.icon] || CI.grid}</span>` : ""}${esc(def.name)} <span class="db-n" id="dbCount">${t("inGroup", { n: def.pcs.length })}</span>${def.example ? `<span class="db-ex">${t("dbExample")}</span>` : ""}</h2>
      <div class="db-how"><span class="mini">${t("dbHow")}:</span>${chips}<a class="chip how link" href="#/fleet?group=${did}">${t("dbOpenAll")} →</a></div></div><!--tabs--></div>`;
}

// The action bar: built-in items can only be duplicated or exported; your own can also be edited and deleted.
function actions(def, ask, asCat, arrange) {
  const here = asCat ? `#/cat?c=${def.id}` : `#/dashboards?d=${def.id}`;
  if (def.preset) {
    setActions(`<span class="ro-chip">${t("roBuiltin")}</span>${def.arranged ? `<span class="own-chip">${t("sxArranged")}</span>` : ""}<span class="mini">${t("acBuiltinHint")}</span>`, [
      { id: "acArrange", label: `${SXI.grip} ${t("glArrange")}`, run: arrange, title: t("sxMoveBuiltinTitle") },
      { id: "acDup", label: t("acDuplicate"), kind: "primary", href: dupHref("preset", def.id), title: t("dbCopyHint") },
      { id: "acExp", label: t("acExport"), run: () => exportItems([], [{ kind: "preset", id: def.id }], def.id) },
    ]);
    return;
  }
  if (ask) {
    setActions(`<span class="db-ask" role="alert">${t("dbDeleteQ", { name: esc(def.name) })}</span>`, [
      { id: "dbDelYes", label: t("dbDelete"), kind: "danger", run: async () => {
        const r = await api("/api/dashboards/delete", { id: def.id });
        if (r.data.mine) { replace("#/dashboards"); setDashboards(r.data); }
      } },
      { id: "dbDelNo", label: t("dbKeep"), run: () => replace(here) },
    ]);
    return;
  }
  setActions(`<span class="own-chip">${t(asCat ? "acOwnCat" : "acOwn")}</span>${def.from ? `<span class="mini">${t("acFrom")}</span>` : ""}`, [
    { id: "acArrange", label: `${SXI.grip} ${t("glArrange")}`, kind: "primary", run: arrange, title: t("glArrangeTitle") },
    { id: "acEdit", label: t("dbEdit"), href: `#/dashboards?edit=${def.id}`, title: t("dbEditTitle") },
    { id: "acDup", label: t("acDuplicate"), href: dupHref("mine", def.id) },
    { id: "acExp", label: t("acExport"), run: () => exportItems([def.id], [], def.name) },
    { id: "dbDel", label: t("dbDelete"), kind: "ghost", run: () => replace(`${here}&del=1`) },
  ]);
}

// --------------------------------------------------------------- widgets
// Each row is filled to 12 columns: the last widget of a row takes what is left.
// size per widget: small, normal (left out), wide, full width; spans on a 12-column grid
const SIZED = { s: (n) => (n >= 12 ? 6 : n <= 4 ? 3 : 4), w: (n) => (n >= 12 ? 12 : n <= 4 ? 6 : 8), f: () => 12 };
export function layout(types, sizes = {}) {
  const out = [];
  let used = 0;
  for (const ty of types) {
    const s = sizes[ty] ? SIZED[sizes[ty]](SPAN[ty] || 6) : SPAN[ty] || 6;
    if (used && used + s > 12) { out[out.length - 1][1] += 12 - used; used = 0; }
    out.push([ty, s]); used = (used + s) % 12;
  }
  if (used && out.length) out[out.length - 1][1] += 12 - used;
  return out;
}

export function makeWidget(type, span, def) {
  const el = document.createElement("section");
  el.className = `card w w-${type}`;
  el.style.gridColumn = `span ${span}`;
  el.dataset.w = type;
  el.innerHTML = `<div class="card-h"><h2>${t("w_" + type)}</h2><span class="sub" data-sub></span><button class="w-exp" title="${t("fcOpen")}" aria-label="${t("fcOpen")}: ${t("w_" + type)}"><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button></div><div class="wb"></div>`;
  const body = el.querySelector(".wb"), sub = el.querySelector("[data-sub]");
  const group = def.preset ? "" : `&group=${def.id}`;
  const w = { el, update: () => {} };
  if (type === "honeycomb") {
    const hc = new Honeycomb(body, { tooltip: tipHtml, maxW: 96,
      onClick: (tile) => (location.hash = `#/fleet?pc=${tile.name}&state=${tile.st}&from=dash`) });
    w.update = (ms) => {
      sub.textContent = t("inGroup", { n: ms.length });
      hc.render(ms.map((m) => ({ key: m.name, name: m.name, st: m.state, cpu: m.cpu, gpu: m.gpu, ram: m.ram, m,
        label: m.paired ? (m.issues.length ? shortText(m.issues[0], m) : t("stOk")) : t("waiting") })));
    };
    w.destroy = () => hc.destroy();
  } else if (type === "status") {
    w.update = (ms) => {
      const c = countStates(ms);
      sub.textContent = t("inGroup", { n: ms.length });
      body.innerHTML = `<div class="sbar">${stackBar(c, ms.length)}</div>` + ["ok", "warn", "crit", "grey"].map((s) =>
        `<a class="srow" href="#/fleet?state=${s}${group}"><span class="sw ${s}"></span><span>${stateLabel(s)}</span><div><i style="width:${ms.length ? (c[s] / ms.length) * 100 : 0}%;background:var(--${s})"></i></div><b class="num">${c[s]}</b></a>`).join("");
    };
  } else if (type === "quality") {
    w.update = (ms) => {
      const p = ms.filter((m) => m.paired), avg = p.length ? Math.round(p.reduce((s, m) => s + m.score, 0) / p.length) : 0;
      const healthy = p.length ? Math.round((p.filter((m) => m.state === "ok").length / p.length) * 100) : 0;
      const worst = [...p].sort((a, b) => a.score - b.score).slice(0, 3);
      const col = avg >= 85 ? "var(--ok)" : avg >= 70 ? "var(--warn)" : "var(--crit)";
      body.innerHTML = `<div class="q"><div class="ring" style="--p:${avg};--c:${col}"><b class="num">${avg}</b><small>/ 100</small></div>
        <div><div class="mini">${t("qScore")}</div><b class="qh">${t("qHealthy", { p: healthy })}</b>
        <div class="mini" style="margin-top:10px">${t("qWorst")}</div>${worst.map((m) => `<a class="qw" href="#/fleet?pc=${m.name}&from=dash"><span class="sw ${m.state}"></span>${m.name}<b class="num">${m.score}</b></a>`).join("")}</div></div>`;
    };
  } else if (type === "trend") {
    w.update = (ms) => {
      const names = ms.map((m) => m.name), h = store.history.slice(-60);
      sub.textContent = t("trendSub", { n: Math.max(1, Math.round((h.length * 2) / 60)) });
      body.innerHTML = `<div class="hist tall">${h.map((pt) => {
        const c = { ok: 0, warn: 0, crit: 0, grey: 0 };
        names.forEach((n) => { const r = pt.perPc[n]; if (r) c[r[4] || "ok"]++; });
        const tot = names.length || 1, px = (n) => (n / tot) * 100 + "%";
        return `<div>${c.crit ? `<i style="height:${px(c.crit)};background:var(--crit)"></i>` : ""}${c.warn ? `<i style="height:${px(c.warn)};background:var(--warn)"></i>` : ""}<i style="height:${px(c.ok)};background:var(--ok);opacity:.85"></i></div>`;
      }).join("")}</div>`;
    };
  } else if (METRIC[type]) {
    const [j, key, col, unit] = METRIC[type];
    w.update = (ms) => {
      const p = ms.filter((m) => m.paired), names = p.map((m) => m.name);
      const st = liveStats(names, j);
      const now = p.length ? Math.round(p.reduce((s, m) => s + m[key], 0) / p.length) : 0;
      const top = type === "temp" ? [...p].sort((a, b) => (b.cpu_temp - b.cpu_temp_normal) - (a.cpu_temp - a.cpu_temp_normal)).slice(0, 5)
        : [...p].sort((a, b) => b[key] - a[key]).slice(0, 5);
      sub.textContent = `${t("avgGroup")}: ${now}${unit}`;
      const plot = st.avg.filter((v) => v != null).length < 2 ? `<div class="chart empty-chart"><span>${t("chartCollecting")}</span></div>`
        : lineChart(groupSeries(st, col), { top: 100, unit: unit.trim() === "%" ? "%" : unit, times: st.times, ends: [t("rngAgoLive"), t("now")], band: [st.min, st.max], col });
      body.innerHTML = `<div class="mchart">${plot}
        <div class="mtop"><div class="mini">${t("topNow")}</div>${top.map((m) => {
          const over = m.cpu_temp - m.cpu_temp_normal;
          return `<a class="mt" href="#/fleet?pc=${m.name}&from=dash"><span>${m.name}</span><div><i style="width:${Math.min(100, m[key])}%;background:${col}"></i></div><b class="num">${m[key]}${unit}</b>${type === "temp" ? `<small class="${over > 12 ? "hot" : ""}">${over >= 0 ? "+" : ""}${over} ${t("overNormal")}</small>` : ""}</a>`;
        }).join("")}</div></div>`;
    };
  } else if (type === "table") {
    let sort = { k: "state", dir: 1 };
    const cols = [["state", t("state")], ["name", t("pc")], ["room", t("room")], ["cpu", "CPU"], ["ram", "RAM"], ["cpu_temp", t("cpuTemp")], ["uptime_h", t("uptime")], ["why", t("why")]];
    let last = [];
    const draw = () => {
      const val = (m, k) => k === "state" ? ORDER[m.state] : k === "room" ? m.room + String(m.seat).padStart(2, "0") : k === "name" ? m.id : m[k] ?? -1;
      const rows = [...last].sort((a, b) => (val(a, sort.k) > val(b, sort.k) ? 1 : val(a, sort.k) < val(b, sort.k) ? -1 : a.id - b.id) * sort.dir);
      body.innerHTML = `<table class="tbl sortable"><tr>${cols.map(([k, l]) => `<th data-k="${k}" class="${sort.k === k ? (sort.dir > 0 ? "asc" : "desc") : ""}" ${k === "why" ? "" : `title="${t("sortHint")}"`}>${l}</th>`).join("")}</tr>
        ${rows.map((m) => `<tr data-pc="${m.name}"><td><span class="pillst ${m.state}">${stateLabel(m.state)}</span></td><td><b>${m.name}</b></td><td>${roomName(m.room)}, ${m.seat}</td>
          <td class="num">${m.paired ? m.cpu + "%" : ""}</td><td class="num">${m.paired ? m.ram + "%" : ""}</td><td class="num">${m.paired ? m.cpu_temp + " °C" : ""}</td>
          <td class="num">${m.paired ? Math.floor(m.uptime_h / 24) + " d " + (m.uptime_h % 24) + " h" : ""}</td><td class="why">${!m.paired ? t("availNotSub") : m.issues.length ? shortText(m.issues[0], m) : ""}</td></tr>`).join("")}</table>`;
      body.querySelectorAll("th[data-k]").forEach((th) => th.dataset.k !== "why" && (th.onclick = () => { sort = { k: th.dataset.k, dir: sort.k === th.dataset.k ? -sort.dir : 1 }; draw(); }));
      body.querySelectorAll("tr[data-pc]").forEach((tr) => (tr.onclick = () => (location.hash = `#/fleet?pc=${tr.dataset.pc}&from=dash`)));
    };
    w.update = (ms) => { last = ms; sub.textContent = t("inGroup", { n: ms.length }); draw(); };
  } else if (type === "problems") {
    w.update = (ms) => {
      const items = ms.filter((m) => m.paired).flatMap((m) => m.issues.map((i) => ({ i, m })))
        .sort((a, b) => (a.i.state === b.i.state ? a.m.id - b.m.id : a.i.state === "crit" ? -1 : 1));
      sub.textContent = String(items.length);
      body.innerHTML = items.length ? `<div class="alist">${items.slice(0, 6).map(({ i, m }) =>
        `<a class="aitem" href="#/fleet?pc=${m.name}&state=${m.state}&from=dash"><span class="bul" style="background:var(--${i.state})"></span><div><b>${m.name}: ${shortText(i, m)}</b><p>${reasonText(i, m)}</p></div><time>${roomName(m.room)}</time></a>`).join("")}</div>`
        + (items.length > 6 ? `<a class="more" href="#/fleet?from=dash${group}">+${items.length - 6} →</a>` : "")
        : `<p class="empty">${t("noProblemsGroup")}</p>`;
    };
  } else if (type === "uptime") {
    w.update = (ms) => {
      const p = ms.filter((m) => m.paired), top = [...p].sort((a, b) => b.uptime_h - a.uptime_h).slice(0, 6);
      const max = Math.max(48, ...top.map((m) => m.uptime_h)), grey = ms.length - p.length;
      sub.textContent = grey ? `${t("notReporting")}: ${grey}` : "";
      body.innerHTML = `<div class="mini" style="padding:2px 0 6px">${t("longestUp")}</div>` + top.map((m) =>
        `<a class="mt up" href="#/fleet?pc=${m.name}&from=dash"><span>${m.name}</span><div><i style="width:${(m.uptime_h / max) * 100}%;background:${m.uptime_h > 48 ? "var(--warn)" : "var(--live)"}"></i><em style="left:${(48 / max) * 100}%"></em></div><b class="num">${Math.floor(m.uptime_h / 24)} d ${m.uptime_h % 24} h</b></a>`).join("");
    };
  }
  return w;
}

function countStates(ms) {
  const c = { ok: 0, warn: 0, crit: 0, grey: 0 };
  ms.forEach((m) => c[m.state]++);
  return c;
}

function stackBar(c, n) {
  return ["crit", "warn", "ok", "grey"].map((s) => c[s] ? `<i style="flex:${c[s]};background:var(--${s})" title="${stateLabel(s)}: ${c[s]}"></i>` : "").join("") || `<i style="flex:1;background:var(--grey)"></i>`;
}


// --------------------------------------------------------------- editor
const SEL_TABS = ["rooms", "kinds", "models", "tags", "rules", "names"];
const RV_CHOICES = ["off", "24h", "2d", "3d", "7d"];
export const THIS_YEAR = new Date().getFullYear();

// The same checks as `rule_match` on the server (dashboards.py).
export function ruleMatch(r, m) {
  if (r === "old") return !!m.year && THIS_YEAR - m.year >= 6;
  if (r === "hdd") return m.disk_kind === "HDD";
  if (r === "ram8") return m.ram_gb <= 8;
  if (r === "disk_hi") return m.paired && m.disk >= 80;
  return false;
}

function builderView(edit, params) {
  const isNew = edit === "new";
  const copy = params.get("copy"), dup = params.get("dup"), tplId = params.get("tpl"), pageId = params.get("page");
  const content = shell("dash", "", t(isNew ? "bNewTitle" : "bEditTitle"));
  let st = null, tab = "rooms", query = "";
  const empty = () => Object.fromEntries(SEL_TABS.map((k) => [k, []]));
  const fill = (sel) => ({ ...empty(), ...Object.fromEntries(Object.entries(sel || {}).map(([k, v]) => [k, [...v]])) });

  function init(ds) {
    if (st) return;
    const preset = isNew && copy && ds.presets.find((p) => p.id === copy);
    const twin = isNew && dup && ds.mine.find((d) => d.id === dup);
    const tpl = isNew && tplId && ds.templates.find((x) => x.id === tplId);
    const page = isNew && pageId && ds.pages[pageId];
    const src = isNew ? null : ds.mine.find((d) => d.id === edit);
    if (!isNew && !src) { replace("#/dashboards"); return; }
    const all = { ...empty(), rooms: [...ds.options.rooms] };
    st = preset ? { id: "", name: t("bCopyOf", { name: t("db_" + preset.id) }), select: all, widgets: [...preset.widgets], place: "dashboards", icon: "grid", from: "preset:" + preset.id, layout: preset.layout, tabs: preset.tabs }
      : twin ? { id: "", name: t("bCopyOf", { name: twin.name }).slice(0, 40), select: fill(twin.select), widgets: [...twin.widgets], place: twin.place, icon: twin.icon, from: "copy:" + twin.id, layout: twin.layout, tabs: twin.tabs }
      : tpl ? { id: "", name: t("tpl_" + tpl.id), select: fill(tpl.select), widgets: [...tpl.widgets], place: tpl.place, icon: tpl.icon, from: "tpl:" + tpl.id, pick: !Object.keys(tpl.select).length, layout: tpl.layout }
      : page ? { id: "", name: t("bCopyOf", { name: t(pageId === "overview" ? "overview" : pageId) }), select: all, widgets: [...page.widgets], place: "sidebar", icon: page.icon, from: "page:" + pageId, layout: page.layout }
      : src ? { id: src.id, rev: src.rev, name: src.name, select: fill(src.select), widgets: [...src.widgets], place: src.place || "dashboards", icon: src.icon || "grid", layout: src.layout }
      : { id: "", name: "", select: empty(), widgets: ["honeycomb", "status", "problems"], place: params.get("place") === "sidebar" ? "sidebar" : "dashboards", icon: "grid" };
    st.sizes = { ...((src || twin)?.sizes || {}) };
    st.review = (src && statusOf("dash:" + src.id)?.cfg?.cadence) || "24h";
    if (!RV_CHOICES.includes(st.review)) st.review = "keep";
    st.reviewWas = src ? st.review : null;
    tab = SEL_TABS.find((k) => st.select[k].length) || "rooms";
    const fromNote = st.from ? `<div class="bld-from">${t("bFromNote", { what: st.from.startsWith("tpl:") ? t("tpl_" + st.from.slice(4)) : st.from.startsWith("preset:") ? t("db_" + st.from.slice(7)) : st.from.startsWith("page:") ? t(st.from.slice(5)) : (ds.mine.find((d) => d.id === st.from.slice(5))?.name || "") })}</div>` : "";
    content.innerHTML = `<div class="bld">
      <div class="card bld-main">${fromNote}
        <div class="field"><label for="bName">${t("bName")}</label><input class="input sans" id="bName" maxlength="40" placeholder="${t("bNamePh")}" value="${esc(st.name)}"></div>
        <div class="bld-place">
          <div class="field"><span class="lbl">${t("bPlace")}</span><div class="sg" id="bPlace" role="radiogroup">${["dashboards", "sidebar"].map((p) => `<button role="radio" data-p="${p}" aria-checked="${st.place === p}" class="${st.place === p ? "on" : ""}">${t("bPlace_" + p)}</button>`).join("")}</div></div>
          <div class="field" id="bIconF"><span class="lbl">${t("bIcon")}</span><div class="ico-pick" id="bIcon" role="radiogroup">${ds.icons.map((i) => `<button role="radio" data-i="${i}" aria-checked="${st.icon === i}" class="${st.icon === i ? "on" : ""}" title="${t("ic_" + i)}" aria-label="${t("ic_" + i)}">${CI[i]}</button>`).join("")}</div></div>
          <div class="field"><label for="bRv">${t("bReview")}</label><select class="input sans small" id="bRv">${(st.review === "keep" ? ["keep", ...RV_CHOICES] : RV_CHOICES).map((c) => `<option value="${c}" ${st.review === c ? "selected" : ""}>${t(c === "keep" ? "bRvKeep" : "rvCad_" + c)}</option>`).join("")}</select></div>
        </div>
        <h3>${t("bPcs")}</h3><p class="mini">${t(st.pick ? "tplPickHint" : "bPcsHint")}</p>
        <div class="bld-tabs" id="selTabs" role="tablist"></div><div class="bld-opts" id="selBody"></div>
        <h3>${t("bWidgets")}</h3><p class="mini">${t("bWidgetsHint")}</p>
        <div class="wpal" id="wpal"></div>
        <h3>${t("bOrder")}</h3><ol class="word" id="word"></ol><p class="mini word-hint" id="wordHint"></p>
      </div>
      <div class="card bld-side">
        <div class="card-h"><h2>${t("bPreview")}</h2><span class="sub" id="bCount"></span></div>
        <div class="bld-map" id="bMap"></div>
        <div class="bld-err" id="bErr" role="alert"></div>
        <div class="bld-btns"><button class="btn primary" id="bSave">${t("bSave")}</button><button class="btn" id="bCancel">${t("bCancel")}</button></div>
      </div></div>`;
    document.getElementById("bName").oninput = (e) => (st.name = e.target.value);
    document.getElementById("bRv").onchange = (e) => (st.review = e.target.value);
    const drawPlace = () => {
      document.querySelectorAll("#bPlace [data-p]").forEach((b) => { b.classList.toggle("on", b.dataset.p === st.place); b.setAttribute("aria-checked", b.dataset.p === st.place); });
      document.querySelectorAll("#bIcon [data-i]").forEach((b) => { b.classList.toggle("on", b.dataset.i === st.icon); b.setAttribute("aria-checked", b.dataset.i === st.icon); });
      document.getElementById("bIconF").classList.toggle("dim", st.place !== "sidebar");
      const h1 = document.querySelector(".header h1");
      if (h1 && isNew) h1.textContent = t(st.place === "sidebar" ? "catNew" : "bNewTitle");
    };
    document.querySelectorAll("#bPlace [data-p]").forEach((b) => (b.onclick = () => { st.place = b.dataset.p; drawPlace(); }));
    document.querySelectorAll("#bIcon [data-i]").forEach((b) => (b.onclick = () => { st.icon = b.dataset.i; drawPlace(); }));
    drawPlace();
    document.getElementById("bSave").onclick = save;
    document.getElementById("bCancel").onclick = back;
    drawTabs(); drawOpts(); drawWidgets(); drawPreview();
  }

  const options = () => store.dashboards.options;
  const label = (k, v) => k === "rooms" ? roomName(v) : k === "kinds" ? t("kind_" + v) : k === "tags" ? t("tag_" + v) : k === "rules" ? t("rule_" + v) : v;
  const machines = () => store.fleet?.machines || [];
  const matches = (m) => st.select.rooms.includes(m.room) || st.select.kinds.includes(m.kind) || st.select.models.includes(m.model)
    || m.tags.some((x) => st.select.tags.includes(x)) || st.select.names.includes(m.name) || st.select.rules.some((r) => ruleMatch(r, m));
  const countFor = (k, v) => machines().filter((m) => k === "rooms" ? m.room === v : k === "kinds" ? m.kind === v : k === "models" ? m.model === v : k === "rules" ? ruleMatch(v, m) : m.tags.includes(v)).length;
  const toggle = (arr, v) => { const i = arr.indexOf(v); i < 0 ? arr.push(v) : arr.splice(i, 1); };

  function drawTabs() {
    const el = document.getElementById("selTabs");
    el.innerHTML = SEL_TABS.map((k) => `<button role="tab" aria-selected="${tab === k}" class="${tab === k ? "on" : ""}" data-tab="${k}">${t("sel_" + k)}${st.select[k].length ? ` <i>${st.select[k].length}</i>` : ""}</button>`).join("");
    el.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => { tab = b.dataset.tab; drawTabs(); drawOpts(); }));
  }

  function drawOpts() {
    const el = document.getElementById("selBody");
    if (tab !== "names") {
      el.innerHTML = options()[tab].map((v) => `<button class="opt ${st.select[tab].includes(v) ? "on" : ""}" data-v="${esc(v)}" aria-pressed="${st.select[tab].includes(v)}">${esc(label(tab, v))} <i>${countFor(tab, v)}</i></button>`).join("");
    } else {
      el.innerHTML = `<input class="input sans small" id="bSearch" placeholder="${t("bSearch")}" value="${esc(query)}"><div class="opt-names">${machines()
        .filter((m) => !query || m.name.toLowerCase().includes(query.toLowerCase()))
        .map((m) => `<button class="opt pc ${st.select.names.includes(m.name) ? "on" : matches(m) ? "via" : ""}" data-v="${m.name}" aria-pressed="${st.select.names.includes(m.name)}"><span class="sw ${m.state}"></span>${m.name}</button>`).join("")}</div>`;
      const s = document.getElementById("bSearch");
      s.oninput = (e) => { query = e.target.value; drawOpts(); const n = document.getElementById("bSearch"); n.focus(); n.setSelectionRange(query.length, query.length); };
    }
    el.querySelectorAll("[data-v]").forEach((b) => (b.onclick = () => { toggle(st.select[tab], b.dataset.v); drawTabs(); drawOpts(); drawPreview(); }));
  }

  function drawWidgets() {
    const all = store.dashboards.widgets;
    document.getElementById("wpal").innerHTML = all.map((w) => `<button class="wp ${st.widgets.includes(w) ? "on" : ""}" data-w="${w}" aria-pressed="${st.widgets.includes(w)}"><b>${t("w_" + w)}</b><small>${t("wd_" + w)}</small></button>`).join("");
    document.querySelectorAll("#wpal [data-w]").forEach((b) => (b.onclick = () => { toggle(st.widgets, b.dataset.w); drawWidgets(); }));
    const ol = document.getElementById("word");
    ol.innerHTML = st.widgets.map((w, i) => `<li draggable="true" data-i="${i}"><span class="grip" aria-hidden="true">⋮⋮</span><b>${t("w_" + w)}</b>
      <select class="w-size" data-size="${w}" aria-label="${t("bSize")}: ${t("w_" + w)}">${["s", "n", "w", "f"].map((z) => `<option value="${z}" ${(st.sizes[w] || "n") === z ? "selected" : ""}>${t("bSize_" + z)}</option>`).join("")}</select>
      <button data-mv="-1" title="${t("bUp")}" ${i === 0 ? "disabled" : ""}>↑</button><button data-mv="1" title="${t("bDown")}" ${i === st.widgets.length - 1 ? "disabled" : ""}>↓</button><button data-rm title="${t("bRemove")}">✕</button></li>`).join("");
    ol.querySelectorAll("li").forEach((li) => {
      const i = +li.dataset.i;
      li.querySelectorAll("[data-mv]").forEach((b) => (b.onclick = () => { move(i, i + +b.dataset.mv); }));
      li.querySelector("[data-rm]").onclick = () => { delete st.sizes[st.widgets[i]]; st.widgets.splice(i, 1); drawWidgets(); };
      li.querySelector("[data-size]").onchange = (e) => { if (e.target.value === "n") delete st.sizes[e.target.dataset.size]; else st.sizes[e.target.dataset.size] = e.target.value; st.rows = true; drawHint(); };
      li.ondragstart = (e) => { e.dataTransfer.setData("text/plain", String(i)); li.classList.add("drag"); };
      li.ondragend = () => li.classList.remove("drag");
      li.ondragover = (e) => { e.preventDefault(); li.classList.add("over"); };
      li.ondragleave = () => li.classList.remove("over");
      li.ondrop = (e) => { e.preventDefault(); move(+e.dataTransfer.getData("text/plain"), i); };
    });
    drawHint();
  }

  function move(from, to) {
    if (to < 0 || to >= st.widgets.length || from === to) return;
    st.rows = true;                 // order changed here: the widgets are laid out again in rows on save
    const [w] = st.widgets.splice(from, 1);
    st.widgets.splice(to, 0, w);
    drawWidgets();
  }

  function drawPreview() {
    const ms = machines(), n = ms.filter(matches).length;
    document.getElementById("bCount").textContent = t("bSelected", { n });
    const map = document.getElementById("bMap");
    map.innerHTML = [...new Set(ms.map((m) => m.room))].map((r) => `<div class="bm-room"><div class="mini">${roomName(r)}</div><div class="bm-pcs">${ms.filter((m) => m.room === r)
      .map((m) => `<button class="bm ${matches(m) ? "in " + m.state : ""}" data-pc="${m.name}" title="${m.name} · ${m.model}">${m.name.slice(3)}</button>`).join("")}</div></div>`).join("");
    map.querySelectorAll("[data-pc]").forEach((b) => (b.onclick = () => { toggle(st.select.names, b.dataset.pc); drawTabs(); drawOpts(); drawPreview(); }));
  }

  // The grid as it was, less the widget types taken off; types added here go to the bottom, one below the other.
  function keepLayout(lo, types) {
    const kit = store.dashboards.kit;
    const items = lo.items.filter((it) => types.includes(it.type)).map((it) => ({ ...it, cfg: { ...it.cfg } }));
    let y = bottom(items);
    for (const ty of types) {
      if (items.some((it) => it.type === ty)) continue;
      const k = kit.types[ty];
      items.push({ id: Math.random().toString(36).slice(2, 8), type: ty, x: 0, y, w: k.w, h: k.h, title: "", locked: false, cfg: { ...(k.defaults || {}) } });
      y += k.h;
    }
    return { v: 2, vars: { ...lo.vars }, items };
  }

  // Order or size changed in this list: rows as the list says, each widget keeping its own settings.
  function rowsLayout(lo, types, sizes) {
    const kit = store.dashboards.kit, items = [];
    let x = 0, y = 0, rowH = 0;
    for (const [ty, span] of layout(types, sizes)) {
      if (x + span > 12) { y += rowH; x = 0; rowH = 0; }
      const old = lo.items.find((it) => it.type === ty), k = kit.types[ty];
      items.push({ ...(old || { id: Math.random().toString(36).slice(2, 8), title: "", cfg: { ...(k.defaults || {}) } }), type: ty, x, y, w: span, h: k.h, locked: false });
      x += span; rowH = Math.max(rowH, k.h);
      if (x >= 12) { y += rowH; x = 0; rowH = 0; }
    }
    return { v: 2, vars: { ...lo.vars }, items };
  }
  function drawHint() {
    const el = document.getElementById("wordHint");
    if (el) el.textContent = st.layout ? t(st.rows ? "bRowsHint" : st.id ? "bArrangeHint" : "bArrangeHintNew") : "";
  }

  async function save() {
    const select = Object.fromEntries(SEL_TABS.filter((k) => st.select[k].length).map((k) => [k, st.select[k]]));
    const sizes = Object.fromEntries(Object.entries(st.sizes).filter(([k]) => st.widgets.includes(k)));
    const body = { id: st.id, name: st.name.trim(), select, widgets: st.widgets, place: st.place, icon: st.icon, sizes };
    if (st.id && st.rev) body.rev = st.rev;
    if (st.from) body.from = st.from;
    if (st.tabs && !st.id) body.tabs = packTabs(st.tabs);      // a copy brings its tabs; an edit keeps them on the server
    if (st.layout) body.layout = st.rows ? rowsLayout(st.layout, st.widgets, st.sizes) : keepLayout(st.layout, st.widgets);
    const r = await api("/api/dashboards/save", body);
    if (!r.ok || !r.data.ok) {
      const known = ["bad_name", "empty_group", "bad_widgets", "too_many", "too_many_side", "changed_elsewhere"];
      document.getElementById("bErr").textContent = t("err_" + (known.includes(r.data.error) ? r.data.error : "generic"));
      return;
    }
    const d = r.data.dashboard;
    setDashboards(r.data);
    if (st.review !== "keep" && st.review !== st.reviewWas) {
      await api("/api/reviews/page", { page: "dash:" + d.id, cfg: { cadence: st.review } });
    }
    loadReviews();
    replace(d.place === "sidebar" ? `#/cat?c=${d.id}` : `#/dashboards?d=${d.id}`);   // Back then skips the editor
  }

  // Listen last: with the list already loaded, init runs at once and needs the helpers above.
  let counted = false;
  const offD = onDashboards(init);
  const offF = onFleet(() => { if (!st) return; updateBadges(); drawPreview(); if (!counted) { counted = true; drawOpts(); } });
  if (!store.dashboards) loadDashboards();
  startPolling();
  return () => { offD(); offF(); };
}
