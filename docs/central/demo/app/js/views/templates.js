// Templates and import/export.
//   #/templates          the gallery: six templates with a live preview, and the built-in items to duplicate
//   #/templates?prev=disks  the same, with that template's preview open in the focus window
//   #/templates?tab=io   export your dashboards and categories, import a file (preview first, then choose)
// Built-in items never change: Duplicate and "Use template" open the editor with a copy.
import { roomName, t } from "../i18n.js";
import { help } from "../help.js";
import { api, loadDashboards, onDashboards, onFleet, setDashboards, startPolling, store } from "../store.js";
import { CI, esc, setActions, shell, updateBadges } from "../shell.js";
import { replace, replaceQuiet } from "../nav.js";
import { openFocus } from "../focus.js";
import { builtinName, dupHref, exportItems } from "../catalog.js";
import { layout, makeWidget } from "./dashboards.js";

const PRESET_IDS = ["quality", "performance", "temperatures", "problems", "availability"];
const PAGE_IDS = ["overview", "deepmonitor", "problems"];

export function templatesView(params) {
  const tab = params.get("tab") === "io" ? "io" : "gallery";
  const content = shell("dash", "", t("tplTitle"));
  content.innerHTML = `<div class="tpl">
    <div class="tpl-hero"><div><div class="rp-kicker">${t("tplKicker")}</div><h2>${t("tplHead")}</h2><p>${t("tplLead")}</p></div>
      <div class="sg" role="tablist">${["gallery", "io"].map((k) => `<button role="tab" aria-selected="${tab === k}" class="${tab === k ? "on" : ""}" data-tab="${k}">${t(k === "io" ? "ioTitle" : "tplGallery")}</button>`).join("")}</div></div>
    <div id="tplBody"></div></div>`;
  content.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => replace(b.dataset.tab === "io" ? "#/templates?tab=io" : "#/templates")));
  setActions(`<span class="mini">${t("tplBarHint")}</span>`, [
    { id: "acNew", label: t("catNew"), kind: "primary", href: "#/dashboards?edit=new&place=sidebar" },
    { id: "acImp", label: t("ioImport"), href: "#/templates?tab=io&sec=import" },
    { id: "acExpAll", label: t("ioExportAll"), run: () => exportItems("all", [], "all") },
  ]);
  let drawn = false;
  const offD = onDashboards((ds) => { if (!drawn || tab === "io") { draw(ds); drawn = true; } });
  const offF = onFleet(() => updateBadges());
  if (!store.dashboards) loadDashboards();
  startPolling();

  function draw(ds) {
    const el = document.getElementById("tplBody");
    if (!el) return;
    if (tab === "gallery") {
      gallery(el, ds);
      const want = params.get("prev"), tp = want && ds.templates.find((x) => x.id === want);
      if (tp) { replaceQuiet("#/templates"); setTimeout(() => preview(tp), 0); }   // a link straight to one preview
      return;
    }
    if (!el.dataset.io) { io(el, ds); el.dataset.io = "1"; } else ioList(ds);
  }
  return () => { offD(); offF(); };
}

// ------------------------------------------------------------- gallery
function gallery(el, ds) {
  const chips = (ws) => ws.map((w) => `<span class="wchip">${t("w_" + w)}</span>`).join("");
  el.innerHTML = `<div class="tpl-grid">${ds.templates.map((tp) => `
      <article class="card tpl-card" data-tpl="${tp.id}">
        <div class="tpl-top"><span class="tpl-ic">${CI[tp.icon]}</span><span class="tpl-place ${tp.place}">${t("bPlace_" + tp.place)}</span></div>
        <h3>${t("tpl_" + tp.id)}</h3><p class="mini">${t("tpl_" + tp.id + "_d")}</p>
        <div class="tpl-pcs">${Object.keys(tp.select).length ? `<b class="num">${tp.pcs.length}</b> ${t(tp.pcs.length === 1 ? "tplPcNow" : "tplPcsNow")}` : `<span class="tpl-pick">${t("tplYouPick")}</span>`}</div>
        <div class="wchips">${chips(tp.widgets)}</div>
        <div class="tpl-btns"><button class="btn sm" data-prev="${tp.id}">${t("tplPreview")}</button>
          <a class="btn sm primary" href="${dupHref("tpl", tp.id)}">${t("tplUse")}</a>
          <button class="btn sm" data-exp="tpl:${tp.id}" title="${t("acExport")}">${t("acExport")}</button></div>
      </article>`).join("")}</div>
    <section class="card tpl-built">
      <div class="card-h"><h2>${t("tplBuiltin")}</h2><span class="ro-chip">${t("roBuiltin")}</span></div>
      <p class="mini">${t("tplBuiltinHint")}</p>
      <div class="tpl-rows">${[...PRESET_IDS.map((id) => ["preset", id, ds.presets.find((p) => p.id === id)?.widgets || [], `#/dashboards?d=${id}`]),
        ...PAGE_IDS.map((id) => ["page", id, ds.pages[id].widgets, id === "overview" ? "#/dashboard" : `#/${id}`])].map(([kind, id, ws, href]) => `
        <div class="tpl-row"><span class="tpl-ic sm">${kind === "page" ? CI[ds.pages[id].icon] : CI.grid}</span>
          <div><a href="${href}"><b>${esc(builtinName(kind, id))}</b></a><small class="mini">${t(kind === "page" ? "tplKindPage" : "tplKindPreset")}</small></div>
          <div class="wchips">${chips(ws)}</div>
          <a class="btn sm" href="${dupHref(kind, id)}">${t("acDuplicate")}</a>
          <button class="btn sm" data-exp="${kind}:${id}">${t("acExport")}</button></div>`).join("")}</div>
    </section>`;
  el.querySelectorAll("[data-prev]").forEach((b) => (b.onclick = () => preview(ds.templates.find((x) => x.id === b.dataset.prev))));
  el.querySelectorAll("[data-exp]").forEach((b) => (b.onclick = () => {
    const [kind, id] = b.dataset.exp.split(":");
    exportItems([], [{ kind, id }], builtinName(kind, id));
  }));
}

// A template with live data, in the focus window. Server room has no PCs yet: the preview uses all of them.
export function preview(tp) {
  const own = Object.keys(tp.select).length > 0;
  const def = { id: "tpl-" + tp.id, name: t("tpl_" + tp.id), pcs: own ? tp.pcs : null, preset: true, widgets: tp.widgets };
  openFocus({
    title: t("tpl_" + tp.id), wide: true,
    sub: own ? t("tplPrevSub", { n: tp.pcs.length }) : t("tplPrevAll"),
    actions: `<a class="btn sm primary" id="fcUse" href="${dupHref("tpl", tp.id)}">${t("tplUse")}</a>`,
    mount(body) {
      body.innerHTML = `<p class="mini tpl-prev-note">${t("tpl_" + tp.id + "_d")} ${t("tplPrevNote")}</p><div class="db-grid" id="fcGrid"></div>`;
      const ws = layout(tp.widgets).map(([type, span]) => makeWidget(type, span, def));
      ws.forEach((w) => w.el.querySelector(".w-exp")?.remove());
      body.querySelector("#fcGrid").replaceChildren(...ws.map((w) => w.el));
      const pick = (f) => (def.pcs ? f.machines.filter((m) => def.pcs.includes(m.name)) : f.machines);
      const draw = (f) => ws.forEach((w) => w.update(pick(f), f));
      if (store.fleet) draw(store.fleet);
      const off = onFleet(draw);
      return () => { off(); ws.forEach((w) => w.destroy && w.destroy()); };
    },
  });
}

// ------------------------------------------------------------- import / export
let file = null;          // the text being imported: kept only on this page, sent to Central for checking

function io(el, ds) {
  const lim = ds.import;
  el.innerHTML = `<div class="io-grid">
    <section class="card io-exp" id="sec_export"><div class="card-h"><h2>${t("ioExport")}</h2></div>
      <p class="mini">${t("ioExportHint")}</p><div class="io-list" id="ioList"></div>
      <div class="io-btns"><button class="btn primary" id="ioExpSel" disabled>${t("ioExportSel")}</button><button class="btn" id="ioExpAll">${t("ioExportAll")}</button></div></section>
    <section class="card io-imp" id="sec_import"><div class="card-h"><h2>${t("ioImport")}</h2></div>
      <ol class="io-steps"><li>${t("ioStep1")}</li><li>${t("ioStep2")}</li><li>${t("ioStep3")}</li></ol>
      <label class="io-drop" for="ioFile"><b>${t("ioPick")}</b><span class="mini">${t("ioLimits", { kb: Math.round(lim.max_bytes / 1024), n: lim.max_items })}</span>
        <input type="file" id="ioFile" accept=".json,application/json"></label>
      <details class="io-paste"><summary>${t("ioPasteSum")}</summary><textarea class="input" id="ioText" rows="6" spellcheck="false" placeholder='{"format": "${lim.format}", "version": ${lim.version}, "items": [...]}'></textarea>
        <button class="btn sm" id="ioPasteGo">${t("ioCheck")}</button></details>
      <div class="io-err" id="ioErr" role="alert"></div><div id="ioPrev"></div>
      <p class="mini io-safe">${t("ioSafe")}</p></section></div>`;
  ioList(ds);
  const q = (id) => document.getElementById(id);
  q("ioExpAll").onclick = () => exportItems("all", [], "all");
  q("ioExpSel").onclick = () => {
    const ids = [...document.querySelectorAll("#ioList input:checked")].map((c) => c.value);
    if (ids.length) exportItems(ids, [], ids.length === 1 ? ds.mine.find((d) => d.id === ids[0])?.name : "selected");
  };
  q("ioFile").onchange = (e) => {
    const f = e.target.files[0];
    if (!f) return;
    if (f.size > lim.max_bytes) { showErr("too_big"); e.target.value = ""; return; }
    const rd = new FileReader();
    rd.onload = () => check(String(rd.result));
    rd.onerror = () => showErr("not_json");
    rd.readAsText(f);
  };
  q("ioPasteGo").onclick = () => check(q("ioText").value);
  if (new URLSearchParams(location.hash.split("?")[1] || "").get("sec") === "import") setTimeout(() => q("sec_import")?.scrollIntoView({ block: "start" }), 50);
}

function ioList(ds) {
  const el = document.getElementById("ioList");
  if (!el) return;
  el.innerHTML = ds.mine.length ? ds.mine.map((d) => `<label class="io-it"><input type="checkbox" value="${d.id}">
      <span class="tpl-ic sm">${CI[d.icon] || CI.grid}</span><b>${esc(d.name)}</b><small class="mini">${t("bPlace_" + (d.place || "dashboards"))} · ${t("inGroup", { n: d.pcs.length })}</small></label>`).join("")
    : `<p class="empty">${t("ioNone")}</p>`;
  const sel = document.getElementById("ioExpSel");
  el.querySelectorAll("input").forEach((c) => (c.onchange = () => (sel.disabled = !el.querySelector("input:checked"))));
}

function showErr(code, detail = "") {
  const el = document.getElementById("ioErr");
  if (el) el.textContent = t("imp_" + code) === "imp_" + code ? t("imp_generic") : t("imp_" + code, { v: detail });
  const p = document.getElementById("ioPrev");
  if (p && code) p.innerHTML = "";
}

async function check(text) {
  showErr("");
  document.getElementById("ioErr").textContent = "";
  file = text;
  const r = await api("/api/catalog/preview", { text });
  if (!r.ok || !r.data.ok) { file = null; showErr(r.data?.error || "generic", r.data?.detail || ""); return; }
  drawPreview(r.data);
}

function drawPreview(p) {
  const el = document.getElementById("ioPrev");
  const c = p.counts;
  const rowHtml = (x) => {
    const st = x.status;
    const what = st === "invalid" ? t("imp_row_" + x.error) === "imp_row_" + x.error ? t("imp_row_generic") : t("imp_row_" + x.error)
      : `${t("bPlace_" + x.place)} · ${x.widgets.length} ${t("ioWidgets")}`;
    const choice = st === "conflict"
      ? `<select class="input sans small" data-n="${x.n}" aria-label="${t("ioChoice")}"><option value="rename">${t("ioRename")}</option><option value="replace">${t("ioReplace")}</option><option value="skip">${t("ioSkip")}</option></select>`
      : st === "new" ? `<select class="input sans small" data-n="${x.n}" aria-label="${t("ioChoice")}"><option value="add">${t("ioAdd")}</option><option value="skip">${t("ioSkip")}</option></select>` : "";
    return `<tr class="io-${st}"><td><span class="io-st ${st}">${t("ioSt_" + st)}</span></td>
      <td>${x.icon ? `<span class="tpl-ic sm">${CI[x.icon] || CI.grid}</span>` : ""}<b>${esc(x.name || "?")}</b>${st === "conflict" ? `<small class="mini">${t("ioClash", { name: esc((store.dashboards.mine.find((d) => d.id === x.with) || {}).name || x.with) })}</small>` : ""}</td>
      <td class="mini">${what}${x.ignored && x.ignored.length ? `<br><span class="io-ign">${t("ioIgnored", { f: esc(x.ignored.join(", ")) })}</span>` : ""}</td><td>${choice}</td></tr>`;
  };
  el.innerHTML = `<div class="io-sum"><span class="io-st new">${t("ioSt_new")}: ${c.new}</span><span class="io-st conflict">${t("ioSt_conflict")}: ${c.conflict}</span><span class="io-st invalid">${t("ioSt_invalid")}: ${c.invalid}</span></div>
    ${p.notes.length ? `<p class="mini io-ign">${t("ioIgnoredTop", { f: esc(p.notes.map((n) => n.slice(4)).join(", ")) })}</p>` : ""}
    ${(p.unknown_rooms || []).length ? `<div class="io-map"><h3>${t("ioMapT")} ${help("rooms_map")}</h3><p class="mini">${t("ioMapSub")}</p>
      ${p.unknown_rooms.map((r) => `<label class="io-map-r"><span class="mono">${esc(r)}</span> → <select class="input sans small" data-map="${esc(r)}" aria-label="${t("ioMapTo", { room: esc(r) })}">
        ${p.known_rooms.map((k) => `<option value="${k}">${esc(roomName(k))}</option>`).join("")}<option value="">${t("ioMapDrop")}</option></select></label>`).join("")}</div>` : ""}
    <table class="tbl io-tbl"><tr><th>${t("ioState")}</th><th>${t("ioName")}</th><th>${t("ioWhat")}</th><th>${t("ioChoice")}</th></tr>${p.rows.map(rowHtml).join("")}</table>
    <div class="io-btns"><button class="btn primary" id="ioGo" ${c.new + c.conflict ? "" : "disabled"}>${t("ioGo")}</button><button class="btn" id="ioCancel">${t("bCancel")}</button></div>
    <div id="ioDone" role="status"></div>`;
  document.getElementById("ioCancel").onclick = () => { file = null; el.innerHTML = ""; const f = document.getElementById("ioFile"); if (f) f.value = ""; };
  document.getElementById("ioGo").onclick = async () => {
    const choices = Object.fromEntries([...el.querySelectorAll("select[data-n]")].map((s) => [s.dataset.n, s.value]));
    const room_map = Object.fromEntries([...el.querySelectorAll("select[data-map]")].map((s) => [s.dataset.map, s.value]));
    const r = await api("/api/catalog/import", { text: file, choices, room_map });
    if (!r.ok || !r.data.ok) { showErr(r.data?.error || "generic"); return; }
    file = null;
    const d = r.data;
    setDashboards(d);
    el.innerHTML = `<div class="io-done"><b>${t("ioDone")}</b><span>${t("ioDoneN", { a: d.added.length, r: d.replaced.length, s: d.skipped.length, i: d.invalid })}</span>
      ${d.added.length ? `<span class="mini">${esc(d.added.join(", "))}</span>` : ""}</div>`;
  };
}
