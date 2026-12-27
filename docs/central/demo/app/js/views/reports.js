// Reports: regular looks at your pages (the rhythm, the decisions, their history on a map),
// the settings with the notification rules, and one page for management to print.
// #/reports, #/reports?day=2026-12-21, #/reports?entry=r12, #/reports?f=hl,
// #/reports?cfg=1&sec=notify, #/reports?view=mgmt&period=week&room=all
import { help } from "../help.js";
import { lang, num, placeName, roomName, t } from "../i18n.js";
import { api, onFleet, startPolling, store } from "../store.js";
import { esc, shell, toast, updateBadges, setActions } from "../shell.js";
import { replaceQuiet } from "../nav.js";
import { download, stamp, toCsv } from "../csv.js";
import { when } from "../when.js";
import { commentText, highlightedHtml, loadReviews, onReviews, pageHref, pageName, rhythmText, setReviews, STAR, verdictChip } from "../review.js";
import { mountSections, SXI } from "../sections.js";
import { reportsSections } from "../sxdetails.js";

const loc = () => (lang() === "pl" ? "pl-PL" : "en-GB");
const dayLabel = (iso) => new Date(iso + "T12:00:00").toLocaleDateString(loc(), { weekday: "short", day: "numeric", month: "short" });
const fullWhen = (ts) => new Date(ts * 1000).toLocaleString(loc(), { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const isoOf = (ts) => { const d = new Date(ts * 1000); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
const ICON = {
  cal: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3.5" y="5" width="17" height="15.5" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4M8 14h3"/></svg>',
  bell: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M6 16V11a6 6 0 0112 0v5l1.5 2h-15z"/><path d="M10 20.5h4"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="8.5"/><path d="M8 12.3l2.7 2.7L16.2 9.4"/></svg>',
  print: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M7 8V3.5h10V8M7 17H4.5v-7.5h15V17H17"/><rect x="7" y="14" width="10" height="6.5" rx="1"/></svg>',
};

export function reportsView(params) {
  if (params.get("view") === "mgmt") return mgmtView(params);
  if (params.get("view") === "plan") return planView();
  if (params.get("cfg")) return configView(params);
  return mainView(params);
}

function withFleet() { const off = onFleet(() => updateBadges()); startPolling(); return off; }

// -- the main page: status, map, history, highlighted, the management report
function mainView(params) {
  const content = shell("reports", "", t("reports"));
  let day = params.get("day"), filter = params.get("f") || "all", editing = null, more = 0;
  const entry = params.get("entry");
  if (entry) filter = "all";
  content.innerHTML = `<div class="rp"><div class="rp-sx" id="rpSx">
    <section class="card rp-hero" data-sx="hero">
      <div class="rp-hero-l">
        <span class="rp-kicker">${t("rpKicker")}</span>
        <h2>${t("rpHead")}</h2>
        <p class="rp-lead">${t("rpLead")}</p>
        <div id="rpStatus"></div>
        <div class="rp-kpis" id="rpKpis"></div>
      </div>
      <div class="rp-map-box">
        <div class="rp-map-h"><b>${t("rpMapTitle")}</b><span class="mini">${t("rpMapSub")}</span></div>
        <div id="rpMap" class="rp-map-wrap"></div>
        <div class="rp-legend"><span><i class="c n"></i>${t("rpLgNone")}</span><span><i class="c m"></i>${t("rpLgManual")}</span><span><i class="c a"></i>${t("rpLgAuto")}</span><span><i class="c m p"></i>${t("rpLgProblem")}</span><span><i class="c m h"></i>${t("rpLgHl")}</span></div>
        <div id="rpDay" class="rp-day"></div>
      </div>
    </section>
    <section class="rp-steps" data-sx="steps" aria-label="${t("rpStepsAria")}">
      ${[["cal", 1], ["bell", 2], ["check", 3]].map(([ic, n]) => `<div class="rp-step"><span class="rp-si">${ICON[ic]}</span><div><b>${n}. ${t("rpStep" + n)}</b><span>${t("rpStep" + n + "s")}</span></div></div>`).join('<span class="rp-arrow" aria-hidden="true">→</span>')}
    </section>
      <section class="card rp-hist" data-sx="hist"><div class="card-h"><h2>${t("rpHistory")}</h2><div class="rp-chips" id="rpF" role="group" aria-label="${t("rpFilter")}"></div></div><div id="rpList" class="rp-list"></div></section>
      <aside class="rp-side" data-sx="side"><div id="rpHl"></div>
        <section class="card rp-mg"><span class="rp-si">${ICON.print}</span><h2>${t("mgTitle")}</h2><p class="mini">${t("rpMgText")}</p>
          <div class="rp-mg-b"><a class="btn sm primary" href="#/reports?view=mgmt&period=week">${t("mgWeek")}</a><a class="btn sm" href="#/reports?view=mgmt&period=month">${t("mgMonth")}</a></div></section>
        <section class="card rp-mg"><span class="rp-si">${ICON.print}</span><h2>${t("upTitle")}</h2><p class="mini">${t("upTile")}</p>
          <div class="rp-mg-b"><a class="btn sm primary" href="#/reports?view=plan">${t("upOpen")}</a></div></section>
      </aside>
    </div></div>`;
  const sx = mountSections(document.getElementById("rpSx"), "reports", reportsSections(), { pageTitle: t("reports") });
  setActions(`<span class="mini">${t("sxMoveTitle")}</span>`, [
    { id: "acMove", label: `${SXI.grip} ${t("sxMovePage")}`, run: () => sx.start(), title: t("sxMoveTitle") },
  ]);

  function draw() {
    const r = store.reviews;
    if (!r) return;
    drawStatus(r);
    drawMap(r);
    drawDay(r);
    drawList(r);
    if (entry && !draw.done) {
      draw.done = true;
      const row = document.getElementById("e_" + entry);
      if (row) { row.scrollIntoView({ block: "center" }); row.classList.add("flash"); }
    }
  }

  function drawStatus(r) {
    const on = r.pages.filter((p) => p.rhythm);
    document.getElementById("rpStatus").innerHTML = r.configured
      ? `<a class="rp-status ok" href="#/reports?cfg=1"><span class="dot"></span><b>${t("rpCfgOn", { n: on.length })}</b><span>${t(r.auto ? "rpAutoOn" : "rpAutoOff")}</span><span class="go">${t("rpChange")} →</span></a>`
      : `<a class="rp-status warn" href="#/reports?cfg=1"><span class="dot"></span><b>${t("rpNotCfg")}</b><span>${t("rpNotCfgSub", { n: on.length })}</span><span class="go">${t("rpConfigure")} →</span></a>`;
    const waiting = r.pages.filter((p) => p.due).length;
    const last = r.history[0];
    const days = r.map.filter((d) => d.manual || d.auto).length;
    const kpi = (v, l, href) => `<${href ? `a href="${href}"` : "div"} class="rp-kpi"><b>${v}</b><span>${l}</span></${href ? "a" : "div"}>`;
    document.getElementById("rpKpis").innerHTML = kpi(waiting, t("rpKWait")) + kpi(last ? when(last.at) : "-", t("rpKLast"))
      + kpi(`${days}<small>/${r.map.length}</small>`, t("rpKDays")) + kpi(r.highlighted.length, t("rpKHl"), "#/reports?f=hl");
  }

  function drawMap(r) {
    const first = r.map[0];
    const pad = first.weekday;
    const cells = [...Array(pad).fill(null), ...r.map];
    const cols = Math.ceil(cells.length / 7);
    const today = r.map[r.map.length - 1].date;
    // a month name over the week its first day falls in; the first column only when the next name is far enough
    const starts = [];
    for (let c = 0; c < cols; c++) {
      const d = cells.slice(c * 7, c * 7 + 7).find((x) => x && x.date.endsWith("-01"));
      if (d) starts.push([c, d.date]);
    }
    if (!starts.length || starts[0][0] >= 3) starts.unshift([0, cells.find(Boolean).date]);
    const at = Object.fromEntries(starts);
    let months = "";
    for (let c = 0; c < cols; c++) months += `<span>${at[c] ? new Date(at[c] + "T12:00:00").toLocaleDateString(loc(), { month: "short" }) : ""}</span>`;
    const wd = [0, 2, 4].map((k) => new Date(2024, 0, 1 + k).toLocaleDateString(loc(), { weekday: "short" }));
    document.getElementById("rpMap").innerHTML = `<div class="rp-months" style="grid-template-columns:repeat(${cols},var(--cell))">${months}</div>
      <div class="rp-map-row"><div class="rp-wd"><span>${wd[0]}</span><span></span><span>${wd[1]}</span><span></span><span>${wd[2]}</span><span></span><span></span></div>
      <div class="rp-map" style="grid-template-columns:repeat(${cols},var(--cell))" role="grid" aria-label="${t("rpMapTitle")}">${cells.map((d) => {
        if (!d) return '<span class="c x" aria-hidden="true"></span>';
        const k = d.manual ? "m" : d.auto ? "a" : "n";
        const tip = `${dayLabel(d.date)}: ${d.manual || d.auto ? t("rpTip", { m: d.manual, a: d.auto }) : t("rpTipNone")}${d.problem ? " · " + t("rpTipP", { n: d.problem }) : ""}`;
        return `<button class="c ${k}${d.problem ? " p" : ""}${d.highlight ? " h" : ""}${d.date === today ? " t" : ""}${d.date === day ? " sel" : ""}" data-day="${d.date}" title="${tip}" aria-label="${tip}"></button>`;
      }).join("")}</div></div>`;
    document.querySelectorAll("#rpMap [data-day]").forEach((b) => (b.onclick = () => {
      day = day === b.dataset.day ? null : b.dataset.day;
      replaceQuiet(day ? `#/reports?day=${day}` : "#/reports");
      drawMap(store.reviews); drawDay(store.reviews);
    }));
  }

  function drawDay(r) {
    const el = document.getElementById("rpDay");
    if (!day) { el.innerHTML = `<p class="mini">${t("rpPickDay")}</p>`; return; }
    const list = r.history.filter((e) => isoOf(e.at) === day).sort((a, b) => a.at - b.at);
    el.innerHTML = `<div class="rp-day-h"><b>${dayLabel(day)}</b><button class="btn sm" id="rpDayX">${t("rpClose")}</button></div>` + (list.length
      ? `<ul>${list.map((e) => `<li><span class="rp-when">${new Date(e.at * 1000).toLocaleTimeString(loc(), { hour: "2-digit", minute: "2-digit" })}</span><a href="${pageHref(e.page)}">${esc(pageName(e.page))}</a>${verdictChip(e)}${e.highlight ? `<span class="rp-star" title="${t("rvHighlight")}">${STAR}</span>` : ""}<span class="rp-com" title="${esc(commentText(e.comment))}">${esc(commentText(e.comment))}</span></li>`).join("")}</ul>`
      : `<p class="mini">${t("rpDayNone")}</p>`);
    document.getElementById("rpDayX").onclick = () => { day = null; replaceQuiet("#/reports"); drawMap(store.reviews); drawDay(store.reviews); };
  }

  const FILTERS = { all: () => true, manual: (e) => !e.auto, auto: (e) => e.auto, problem: (e) => e.verdict === "problem", hl: (e) => e.highlight };
  function drawList(r) {
    document.getElementById("rpF").innerHTML = Object.keys(FILTERS).map((k) => `<button class="${filter === k ? "on" : ""}" data-f="${k}">${t("rpF_" + k)} <small>${r.history.filter(FILTERS[k]).length}</small></button>`).join("");
    document.querySelectorAll("#rpF [data-f]").forEach((b) => (b.onclick = () => { filter = b.dataset.f; more = 0; replaceQuiet(filter === "all" ? "#/reports" : `#/reports?f=${filter}`); drawList(store.reviews); }));
    const list = r.history.filter(FILTERS[filter]);
    const shown = list.slice(0, 40 + more);
    const el = document.getElementById("rpList");
    el.innerHTML = (shown.length ? shown.map((e) => (editing === e.id ? editRow(e) : row(e))).join("") : `<p class="mini">${t("rpNone")}</p>`)
      + (list.length > shown.length ? `<button class="btn sm rp-more" id="rpMore">${t("rpMore", { n: list.length - shown.length })}</button>` : "");
    el.querySelectorAll("[data-edit]").forEach((b) => (b.onclick = () => { editing = b.dataset.edit; drawList(store.reviews); document.getElementById("edText")?.focus(); }));
    const m = document.getElementById("rpMore");
    if (m) m.onclick = () => { more += 40; drawList(store.reviews); };
    const form = document.getElementById("edForm");
    if (form) {
      form.querySelector("[data-cancel]").onclick = () => { editing = null; drawList(store.reviews); };
      form.onsubmit = async (ev) => {
        ev.preventDefault();
        const res = await api("/api/reviews/edit", { id: editing, verdict: form.querySelector("input[name=edV]:checked").value,
          comment: document.getElementById("edText").value, highlight: document.getElementById("edHl").checked });
        if (!res.ok) { document.getElementById("edErr").textContent = t("r_" + (res.data.error || "net")); return; }
        editing = null;
        setReviews(res.data);
      };
    }
  }

  const row = (e) => `<div class="rp-row" id="e_${e.id}">
      <span class="rp-when">${fullWhen(e.at)}</span>
      <a class="rp-page" href="${pageHref(e.page)}" title="${esc(pageName(e.page))}">${esc(pageName(e.page))}</a>
      <span class="rp-chips-in">${verdictChip(e)}${e.problems ? `<span class="rv-v num">${t("rpProblems", { n: e.problems })}</span>` : ""}${e.highlight ? `<span class="rp-star" title="${t("rvHighlight")}">${STAR}</span>` : ""}</span>
      <span class="rp-com" title="${esc(commentText(e.comment))}">${esc(commentText(e.comment))}${e.edited_at ? ` <small class="rp-ed">${t("rpEdited", { when: when(e.edited_at) })}</small>` : ""}</span>
      <button class="btn sm" data-edit="${e.id}">${t("rpEdit")}</button></div>`;
  const editRow = (e) => `<form class="rp-row rp-edit" id="edForm">
      <span class="rp-when">${fullWhen(e.at)}</span><b class="rp-page">${esc(pageName(e.page))}</b>
      <div class="rp-edv" role="radiogroup">${["ok", "problem", "note"].map((v) => `<label class="rv-v ${v === "ok" ? "ok" : v === "problem" ? "bad" : "note"}"><input type="radio" name="edV" value="${v}" ${e.verdict === v ? "checked" : ""}> ${t("rvV_" + v)}</label>`).join("")}</div>
      <textarea id="edText" maxlength="300" rows="2" aria-label="${t("rvComment")}" placeholder="${t("rvCommentPh")}">${esc(commentText(e.comment))}</textarea>
      <label class="rv-chk sm"><input type="checkbox" id="edHl" ${e.highlight ? "checked" : ""}> <b>${t("rvHighlight")}</b></label>
      <div class="rp-edf"><button class="btn sm primary" type="submit">${t("saveSection")}</button><button class="btn sm" type="button" data-cancel>${t("bCancel")}</button><span class="rv-err" id="edErr" role="alert"></span></div></form>`;

  const offs = [onReviews(draw), withFleet()];
  const hl = document.getElementById("rpHl");
  offs.push(onReviews(() => { const d = hl.querySelector("details"); hl.innerHTML = highlightedHtml({ open: d ? d.open : true, limit: 6 }); }));
  loadReviews();
  offs.push(() => sx.destroy());
  return () => offs.forEach((f) => f());
}

// -- Configure reports: rhythm per page, Auto Report Support, ignored categories, notification rules
async function configView(params) {
  const content = shell("reports", "", t("rpCfgTitle"));
  const r = store.reviews || await loadReviews();
  if (!r) return null;
  const pages = Object.fromEntries(r.pages.map((p) => [p.id, { ...p.cfg }]));
  const notify = { ...r.notify, sections: r.notify.sections ? [...r.notify.sections] : null };
  const ignore = new Set(r.ignore);
  const CADS = ["off", "24h", "2d", "3d", "7d", "custom", "monthly"];
  const opt = (v, cur, label) => `<option value="${v}" ${v === cur ? "selected" : ""}>${label}</option>`;
  content.innerHTML = `<form class="rc" id="rcForm" novalidate>
    <div class="card rc-top"><div><h2>${t("rpCfgTitle")}</h2><p class="mini">${t("rpCfgIntro")}</p></div>
      <div class="rc-actions"><a class="btn sm" href="#/reports">${t("bCancel")}</a><button class="btn sm primary" type="submit">${t("rpCfgSave")}</button></div></div>
    <p class="rc-msg" id="rcMsg" role="status"></p>
    <div class="rc-grid">
      <section class="card rc-sec" id="sec_rhythm"><h2>${t("rcRhythm")} ${help("review")}</h2><p class="mini">${t("rcRhythmSub")}</p>
        <table class="tbl rc-tbl"><thead><tr><th>${t("rcPage")}</th><th>${t("rcEvery")}</th><th>${t("rcNext")}</th></tr></thead><tbody>
        ${r.pages.map((p) => `<tr data-p="${p.id}"><td><a href="${pageHref(p.id)}">${esc(pageName(p.id))}</a>${p.id.startsWith("dash:") ? `<small class="mini"> ${t("rcMine")}</small>` : ""}</td>
          <td><div class="rc-cad"><select data-cad aria-label="${t("rcEvery")}: ${esc(pageName(p.id))}">${CADS.map((c) => opt(c, p.cfg.cadence, t("rcCad_" + c))).join("")}</select>
            <label class="rc-x" data-x="custom" ${p.cfg.cadence === "custom" ? "" : "hidden"}>${t("rcHours")} <input type="number" min="1" max="720" data-hours value="${p.cfg.hours || 12}"></label>
            <label class="rc-x" data-x="monthly" ${p.cfg.cadence === "monthly" ? "" : "hidden"}>${t("rcDay")} <input type="number" min="1" max="31" data-day value="${p.cfg.day || 1}"></label></div></td>
          <td class="mini">${p.due ? `<b class="rc-due">${t("rcDueNow")}</b>` : p.silenced ? t("rcSilenced") : p.next ? when(p.next) : t("rcNoNext")}</td></tr>`).join("")}
        </tbody></table></section>
      <div class="rc-col">
        <section class="card rc-sec" id="sec_auto"><h2>${t("rcAuto")} ${help("autorep")}</h2><p class="mini">${t("rcAutoSub")}</p>
          <label class="rv-chk"><input type="checkbox" id="rcAutoOn" ${r.auto ? "checked" : ""}> <span><b>${t("rcAutoOn")}</b><small>${t("rcAutoOnSub")}</small></span></label>
          <label class="rc-inline">${t("rcAutoAfter")} <input type="number" min="1" max="48" id="rcAfter" value="${r.auto_after_h}"> ${t("rcHoursUnit")}</label></section>
        <section class="card rc-sec" id="sec_ignore"><h2>${t("rcIgnore")}</h2><p class="mini">${t("rcIgnoreSub")}</p>
          <div class="rc-cats">${r.categories.map((c) => `<label class="rc-cat"><input type="checkbox" data-cat="${c}" ${ignore.has(c) ? "checked" : ""}> ${t("cat_" + c)}</label>`).join("")}</div>
          <p class="mini">${t("rcOwnCats")} <a href="#sec_rhythm">${t("rcOwnCatsGo")} ↑</a></p></section>
      </div>
      <section class="card rc-sec rc-notify" id="sec_notify"><h2>${t("rcNotify")}</h2><p class="mini">${t("rcNotifySub")}</p>
        <div class="rc-n-grid">
          <fieldset><legend>${t("rcSections")}</legend>
            <label class="rc-cat"><input type="checkbox" id="rcAll" ${notify.sections === null ? "checked" : ""}> <b>${t("rcAllPages")}</b></label>
            <div class="rc-cats" id="rcSecs">${r.pages.map((p) => `<label class="rc-cat"><input type="checkbox" data-sec="${p.id}" ${notify.sections === null || notify.sections.includes(p.id) ? "checked" : ""} ${notify.sections === null ? "disabled" : ""}> ${esc(pageName(p.id))}</label>`).join("")}</div></fieldset>
          <fieldset><legend>${t("rcHowOften")}</legend>
            ${["cadence", "daily", "hours"].map((k) => `<label class="rc-radio"><input type="radio" name="rcSug" value="${k}" ${notify.suggest === k ? "checked" : ""}> <span><b>${t("rcSug_" + k)}</b><small>${t("rcSug_" + k + "s")}</small></span></label>`).join("")}
            <label class="rc-inline">${t("rcEveryH")} <input type="number" min="1" max="24" id="rcEvery" value="${notify.every_h}"> ${t("rcHoursUnit")}</label></fieldset>
          <fieldset><legend>${t("rcQuiet")}</legend>
            <label class="rv-chk"><input type="checkbox" id="rcQuietOn" ${notify.quiet ? "checked" : ""}> <span><b>${t("rcQuietOn")}</b><small>${t("rcQuietSub")}</small></span></label>
            <div class="rc-inline">${t("rcFrom")} <input type="time" id="rcQf" value="${notify.quiet_from}"> ${t("rcTo")} <input type="time" id="rcQt" value="${notify.quiet_to}"></div>
            <p class="mini">${t("rcSimNote")}</p></fieldset>
          <fieldset><legend>${t("rcShowOnly")}</legend><p class="mini">${t("rcShowOnlySub")}</p>
            <div class="rc-cats">${r.categories.map((c) => `<label class="rc-cat"><input type="checkbox" data-so="${c}" ${(notify.show_only || []).includes(c) ? "" : "checked"}> ${t("cat_" + c)}</label>`).join("")}</div></fieldset>
          <fieldset><legend>${t("rcMail")}</legend><p class="mini">${t("rcMailSub")}</p>
            <button type="button" class="btn sm" id="rcTestMail">${t("rcTestMail")}</button> <a class="mini" href="#/outbox">${t("outboxTitle")} →</a></fieldset>
        </div></section>
      ${r.demo ? `<section class="card rc-sec rc-dev" id="sec_dev"><h2>${t("rcDev")}</h2><p class="mini">${t("rcDevSub")}</p><div id="rcClock"></div></section>` : ""}
    </div></form>`;

  const form = document.getElementById("rcForm");
  document.getElementById("rcTestMail").onclick = () => sendReport("test", t("obSubj_test"), t("obSum_test"), false);
  form.querySelectorAll("tr[data-p]").forEach((tr) => {
    const sel = tr.querySelector("[data-cad]");
    sel.onchange = () => tr.querySelectorAll("[data-x]").forEach((x) => (x.hidden = x.dataset.x !== sel.value));
  });
  document.getElementById("rcAll").onchange = (e) => form.querySelectorAll("[data-sec]").forEach((c) => { c.disabled = e.target.checked; if (e.target.checked) c.checked = true; });
  const sec = params.get("sec");
  if (sec) document.getElementById("sec_" + sec)?.scrollIntoView({ block: "start" });

  function collect() {
    const out = { pages: {}, auto: document.getElementById("rcAutoOn").checked, auto_after_h: +document.getElementById("rcAfter").value,
      ignore: [...form.querySelectorAll("[data-cat]:checked")].map((c) => c.dataset.cat) };
    form.querySelectorAll("tr[data-p]").forEach((tr) => {
      const c = { cadence: tr.querySelector("[data-cad]").value };
      if (c.cadence === "custom") c.hours = +tr.querySelector("[data-hours]").value;
      if (c.cadence === "monthly") c.day = +tr.querySelector("[data-day]").value;
      out.pages[tr.dataset.p] = c;
    });
    out.notify = { sections: document.getElementById("rcAll").checked ? null : [...form.querySelectorAll("[data-sec]:checked")].map((c) => c.dataset.sec),
      suggest: form.querySelector("input[name=rcSug]:checked").value, every_h: +document.getElementById("rcEvery").value,
      quiet: document.getElementById("rcQuietOn").checked, quiet_from: document.getElementById("rcQf").value, quiet_to: document.getElementById("rcQt").value,
      show_only: [...form.querySelectorAll("[data-so]:not(:checked)")].map((c) => c.dataset.so) };
    return out;
  }
  form.onsubmit = async (e) => {
    e.preventDefault();
    const res = await api("/api/reviews/config", collect());
    const msg = document.getElementById("rcMsg");
    if (!res.ok) { msg.className = "rc-msg err"; msg.textContent = t("r_" + (res.data.error || "net")); return; }
    setReviews(res.data);
    msg.className = "rc-msg ok";
    msg.innerHTML = `${t("rcSaved")} <a href="#/reports">${t("rcToReports")} →</a>`;
    msg.scrollIntoView({ block: "nearest" });
  };

  // dev time switch: every launch (the simulation) or the real rhythm, and a clock that can jump ahead
  function drawClock(d) {
    const el = document.getElementById("rcClock");
    if (!el) return;
    el.innerHTML = `<div class="rc-dev-row" role="radiogroup">${["launch", "real"].map((m) => `<label class="rc-radio"><input type="radio" name="rcMode" value="${m}" ${d.mode === m ? "checked" : ""}> <span><b>${t("rcMode_" + m)}</b><small>${t("rcMode_" + m + "s")}</small></span></label>`).join("")}</div>
      <div class="rc-dev-row"><span class="rc-clock">${t("rcClock")} <b>${fullWhen(d.now)}</b>${d.offset_h ? ` <span class="rv-v note">+${num(d.offset_h, 1)} h</span>` : ""}</span>
        ${[[1, "rcPlus1h"], [24, "rcPlus1d"], [168, "rcPlus7d"]].map(([h, k]) => `<button type="button" class="btn sm" data-shift="${h}">${t(k)}</button>`).join("")}
        <button type="button" class="btn sm" data-reset>${t("rcReset")}</button></div>
      <p class="mini">${t("rcDevWaiting", { n: d.pages.filter((p) => p.due).length })}</p>`;
    el.querySelectorAll("input[name=rcMode]").forEach((i) => (i.onchange = () => clock({ mode: i.value })));
    el.querySelectorAll("[data-shift]").forEach((b) => (b.onclick = () => clock({ shift_h: +b.dataset.shift })));
    el.querySelector("[data-reset]").onclick = () => clock({ reset: true });
  }
  async function clock(body) {
    const res = await api("/api/reviews/clock", body);
    if (res.ok) setReviews(res.data);
  }
  return onReviews(drawClock);
}

// -- the management report: one page, print or CSV
async function mgmtView(params) {
  const period = params.get("period") === "month" ? "month" : "week";
  const room = params.get("room") || "all";
  const content = shell("reports", "", t("mgTitle"));
  content.innerHTML = `<div class="mg"><div class="card mg-tools no-print">
      <div class="mg-seg" role="group" aria-label="${t("mgPeriod")}">${["week", "month"].map((p) => `<a class="${p === period ? "on" : ""}" href="#/reports?view=mgmt&period=${p}&room=${room}">${t(p === "week" ? "mgWeek" : "mgMonth")}</a>`).join("")}</div>
      <label class="mg-room">${t("mgRoom")} <select id="mgRoom"><option value="all">${t("mgAllRooms")}</option></select></label>
      <span class="mg-sp"></span>
      <button class="btn sm" id="mgCsv">CSV</button><button class="btn sm" id="mgSend" title="${t("mgSendTip")}">${t("mgSend")}</button><button class="btn sm primary" id="mgPrint">${ICON.print} ${t("mgPrint")}</button></div>
    <p class="mini no-print mg-how">${t("mgHow")}</p>
    ${store.status?.acting ? "" : `<div class="card mg-auto no-print" id="mgAuto"></div>`}
    <article class="mg-sheet" id="mgSheet"><p class="mini">${t("loading")}</p></article></div>`;
  const res = await api(`/api/reports/management?period=${period}&room=${encodeURIComponent(room)}`);
  if (!res.ok) { document.getElementById("mgSheet").innerHTML = `<p class="mini">${t("r_" + (res.data.error || "net"))}</p>`; return withFleet(); }
  const d = res.data;
  const rooms = [...new Set((store.fleet?.machines || []).map((m) => m.room))];
  const sel = document.getElementById("mgRoom");
  sel.innerHTML += (rooms.length ? rooms : ["lab1", "lab2", "staff"]).map((x) => `<option value="${x}" ${x === room ? "selected" : ""}>${esc(roomName(x))}</option>`).join("");
  sel.value = room;
  sel.onchange = () => (location.hash = `#/reports?view=mgmt&period=${period}&room=${sel.value}`);
  const span = `${new Date(d.from * 1000).toLocaleDateString(loc(), { day: "numeric", month: "short" })} - ${new Date(d.to * 1000).toLocaleDateString(loc(), { day: "numeric", month: "short", year: "numeric" })}`;
  const h = d.health;
  const good = h.ok;
  const need = h.warn + h.crit;
  const where = room === "all" ? placeName() : `${placeName()} · ${roomName(room)}`;
  const summary = [t(period === "week" ? "mgSumW" : "mgSumM", { ok: good, n: h.pcs }) + (h.availability != null ? " " + t("mgSumAvail", { p: num(h.availability, 1) }) : ""),
    t("mgSumFixed", { c: d.fixed.closed, o: d.fixed.open }),
    t("mgSumAct", { d: d.disks.length, r: d.replace.length }), cmpText(d)].filter(Boolean).join(" ");
  const bars = d.top.length ? (() => { const max = d.top[0].n; return d.top.map((x) => `<li><span class="mg-bl" title="${esc(t("pn_" + x.code))}">${esc(t("pn_" + x.code))}</span><span class="mg-bar"><i style="width:${Math.max(6, (x.n / max) * 100)}%"></i></span><b>${x.n}</b>${d.prev ? `<small class="mg-was">${t("mgWas", { n: d.prev.by_code[x.code] ?? 0 })}</small>` : ""}</li>`).join(""); })() : `<li class="mini">${t("mgNoProblems")}</li>`;
  const why = (w) => t("mgWhy_" + w.k, { n: w.v != null ? num(w.v, w.k === "avail" ? 1 : 0) : "" });
  document.getElementById("mgSheet").innerHTML = `
    <header class="mg-head"><div><span class="mg-kicker">${t("mgKicker")}</span><h2>${t(period === "week" ? "mgHeadW" : "mgHeadM")}</h2><p>${esc(where)} · ${span}</p></div>
      <div class="mg-brand"><img src="assets/logo_small.svg" width="28" height="28" alt=""><span>PC Workman Central</span></div></header>
    <p class="mg-sum">${summary}</p>
    <div class="mg-big">
      <div><b>${good}<small>/${h.pcs}</small></b><span>${t("mgBigOk")}</span></div>
      <div><b>${h.availability != null ? num(h.availability, 1) + "%" : "-"}</b><span>${t("mgBigAvail")}</span>${d.prev?.availability != null ? `<small class="mg-was">${t("mgWas", { n: num(d.prev.availability, 1) + "%" })}</small>` : ""}</div>
      <div><b>${d.problems}</b><span>${t("mgBigProblems")}</span>${d.prev ? `<small class="mg-was">${t("mgWas", { n: d.prev.problems })}</small>` : ""}</div>
      <div><b>${d.fixed.closed}</b><span>${t("mgBigFixed")}</span></div>
      <div class="${need ? "warn" : ""}"><b>${need}</b><span>${t("mgBigNeed")}</span></div></div>
    <div class="mg-cols">
      <section><h3>${t("mgTop")}</h3><ul class="mg-bars">${bars}</ul></section>
      <section><h3>${t("mgFixed")}</h3><p>${t("mgFixedText", { c: d.fixed.closed, own: d.fixed.on_their_own, ppl: d.fixed.by_people, o: d.fixed.open })}</p>
        <h3>${t("mgLooks")}</h3><p>${t("mgLooksText", { days: d.reviews.days, n: d.days, m: d.reviews.manual, a: d.reviews.auto, p: d.reviews.problem })}</p>
        ${d.reviews.highlighted.length ? `<ul class="mg-notes">${d.reviews.highlighted.map((e) => `<li><b>${new Date(e.at * 1000).toLocaleDateString(loc(), { day: "numeric", month: "short" })}</b> ${esc(commentText(e.comment)) || t("hlNoComment")}</li>`).join("")}</ul>` : ""}</section></div>
    <section><h3>${t("mgDisks")}</h3>${d.disks.length ? `<table class="mg-tbl"><thead><tr><th>${t("mgPc")}</th><th>${t("mgRoomCol")}</th><th>${t("mgUsed")}</th><th>${t("mgDrive")}</th><th>${t("mgLeft")}</th></tr></thead><tbody>
      ${d.disks.map((x) => `<tr><td>${x.pc}</td><td>${esc(roomName(x.room))}</td><td>${x.used}%</td><td>${x.kind} ${x.gb} GB</td><td>${t("mgDaysLeft", { n: x.days_left })}</td></tr>`).join("")}</tbody></table>` : `<p class="mini">${t("mgNoDisks")}</p>`}</section>
    <section><h3>${t("mgReplace")}</h3><p class="mini">${t("mgReplaceSub")}</p>${d.replace.length ? `<table class="mg-tbl"><thead><tr><th>${t("mgPc")}</th><th>${t("mgRoomCol")}</th><th>${t("mgModel")}</th><th>${t("mgWhy")}</th></tr></thead><tbody>
      ${d.replace.map((x) => `<tr><td>${x.pc}</td><td>${esc(roomName(x.room))}</td><td>${esc(x.model)}${x.year ? ` (${x.year})` : ""}</td><td>${x.why.map(why).join(", ")}</td></tr>`).join("")}</tbody></table>` : `<p class="mini">${t("mgNoReplace")}</p>`}</section>
    <footer class="mg-foot">${t("mgFoot", { when: fullWhen(d.to) })}</footer>`;

  autoCard();
  document.getElementById("mgPrint").onclick = () => window.print();
  document.getElementById("mgSend").onclick = () => sendReport("mgmt", t(period === "week" ? "mgHeadW" : "mgHeadM") + " · " + where, summary,
    need === 0 && d.fixed.closed === 0 && !d.disks.length && !d.replace.length);
  document.getElementById("mgCsv").onclick = () => {
    const S = (k) => t(k);
    const rows = [[S("mgCsvSummary"), S("mgBigOk"), `${good}/${h.pcs}`], [S("mgCsvSummary"), S("mgBigAvail"), h.availability ?? ""],
      [S("mgCsvSummary"), S("mgBigFixed"), d.fixed.closed], [S("mgCsvSummary"), S("mgBigNeed"), need],
      ...d.top.map((x) => [S("mgTop"), t("pn_" + x.code), x.n]),
      ...d.disks.map((x) => [S("mgDisks"), `${x.pc} (${roomName(x.room)})`, `${x.used}%`]),
      ...d.replace.map((x) => [S("mgReplace"), `${x.pc} (${roomName(x.room)})`, x.why.map(why).join(", ")]),
      [S("mgLooks"), S("rpLgManual"), d.reviews.manual], [S("mgLooks"), S("rpLgAuto"), d.reviews.auto]];
    download(`central_report_${period}_${room}_${stamp()}.csv`, toCsv([S("mgCsvSection"), S("mgCsvItem"), S("mgCsvValue")], rows));
  };
  return withFleet();
}

// "Compared with the week before": one sentence the head can read without the numbers above.
export function cmpText(d) {
  if (!d.prev) return "";
  const diff = d.problems - d.prev.problems;
  const key = d.period === "week" ? "W" : "M";
  const base = Math.max(1, d.prev.problems);
  if (Math.abs(diff) / base < 0.1) return t("mgCmpSame" + key, { n: d.problems, was: d.prev.problems });
  return t((diff > 0 ? "mgCmpMore" : "mgCmpLess") + key, { n: d.problems, was: d.prev.problems });
}

// Sending on its own: every Monday or on the 1st, at an hour, to the recipients from Central settings.
async function autoCard() {
  const box = document.getElementById("mgAuto");
  if (!box) return;
  const r = await api("/api/reports/auto");
  if (!r.ok) { box.remove(); return; }
  const draw = (a) => {
    const rooms = [...new Set((store.fleet?.machines || []).map((m) => m.room))];
    box.innerHTML = `<div class="card-h"><h2>${t("maT")}</h2><span class="sub">${t("maSub")}</span></div>
      <div class="pad ma-row"><label class="sw-l"><input type="checkbox" id="maOn" ${a.on ? "checked" : ""}> ${t("maOn")}</label>
        <label>${t("mgPeriod")} <select id="maPer"><option value="week" ${a.period === "week" ? "selected" : ""}>${t("maWeek")}</option><option value="month" ${a.period === "month" ? "selected" : ""}>${t("maMonth")}</option></select></label>
        <label>${t("maHour")} <select id="maHour">${a.hours.map((h) => `<option value="${h}" ${h === a.hour ? "selected" : ""}>${String(h).padStart(2, "0")}:00</option>`).join("")}</select></label>
        <label>${t("mgRoom")} <select id="maRoom"><option value="all">${t("mgAllRooms")}</option>${rooms.map((x) => `<option value="${x}" ${x === a.room ? "selected" : ""}>${esc(roomName(x))}</option>`).join("")}</select></label>
        <button class="btn sm primary" id="maSave">${t("maSave")}</button></div>
      <p class="mini pad ma-state" aria-live="polite">${a.on ? t("maNext", { at: when(a.next), n: a.recipients }) : t("maOff")}${a.on && !a.recipients ? ` <a href="#/central?sec=notify">${t("mgNoRecipients")}</a>` : ""}
        ${a.last_sent ? ` · ${t("maLast", { at: when(a.last_sent.at) })} <a href="#/outbox?m=${a.last_sent.id}">${t("maOpen")}</a>` : ""}</p>`;
    document.getElementById("maSave").onclick = async () => {
      const res = await api("/api/reports/auto", { on: document.getElementById("maOn").checked, period: document.getElementById("maPer").value,
        hour: Number(document.getElementById("maHour").value), room: document.getElementById("maRoom").value });
      if (res.ok) { draw(res.data); toast(t("maSaved")); } else toast(t("r_" + (res.data.error || "net")));
    };
  };
  draw(r.data);
}

// Into the outbox (simulated delivery): to the recipients from Central settings.
async function sendReport(kind, subject, summary, empty) {
  const r = await api("/api/outbox/send", { kind, to: "recipients", subject, summary, empty, size_kb: kind === "mgmt" ? 38 : 2 });
  if (r.ok) {
    toast(r.data.item.status === "held" ? t("mgHeld") : t("mgQueued", { n: r.data.item.to.length }));
    return;
  }
  toast(r.data.error === "no_recipient" ? t("mgNoRecipients") : t("obErr_x"));
  if (r.data.error === "no_recipient") setTimeout(() => { location.hash = "#/central?sec=notify"; }, 1200);
}

// -- the replacement plan: what to buy for which PC, priced with the admin's own numbers
async function planView() {
  const content = shell("reports", t("reports"), t("upTitle"));
  const viewer = store.status?.acting?.role === "viewer";
  content.innerHTML = `<div class="mg"><div class="card mg-tools no-print"><a class="btn sm" href="#/reports">${t("upBack")}</a><span class="mg-sp"></span>
      <button class="btn sm" id="upCsv">CSV</button><button class="btn sm primary" id="upPrint">${ICON.print} ${t("mgPrint")}</button></div>
    ${viewer ? "" : `<form class="card up-form no-print" id="upForm"><div class="card-h"><h2>${t("upPrices")}</h2><span class="sub">${t("upPricesSub")}</span></div>
      <div class="up-fields">${["pc", "drive", "ssd", "ram"].map((k) => `<label>${t("upI_" + k)}<input type="number" min="0" max="100000" step="1" id="up_${k}" inputmode="numeric"></label>`).join("")}
        <label>${t("upCurrency")}<input type="text" id="up_currency" maxlength="6" placeholder="${t("upCurrencyPh")}"></label>
        <label>${t("upOld")}<input type="number" min="3" max="15" step="1" id="up_old_years"></label></div>
      <div class="cf-foot"><button class="btn sm primary" type="submit">${t("saveSection")}</button><span class="cf-msg" id="upMsg" role="status"></span></div></form>`}
    <div id="upSheet"><p class="mini">${t("loading")}</p></div></div>`;
  let data = null;
  const money = (n, cur) => (n ? `${num(n)}${cur ? " " + esc(cur) : ""}` : t("upNoPrice"));
  async function load() {
    const r = await api("/api/upgrade_plan");
    const el = document.getElementById("upSheet");
    if (!el) return;
    if (!r.ok) { el.innerHTML = `<div class="card"><p class="mini pad">${t("sxErr")}</p></div>`; return; }
    data = r.data;
    const p = data.prices;
    if (!viewer) ["pc", "drive", "ssd", "ram", "currency", "old_years"].forEach((k) => { const i = document.getElementById("up_" + k); if (i && document.activeElement !== i) i.value = p[k] || (k === "currency" ? "" : k === "old_years" ? 8 : ""); });
    el.innerHTML = `<article class="mg-sheet up-sheet">
      <div class="mg-head"><div><span class="mg-kicker">${t("upKicker")}</span><h2>${t("upTitle")}</h2><p>${t("upLead", { y: p.old_years })}</p></div>
        <div class="mg-brand">PC Workman Central · ${new Date().toLocaleDateString()}</div></div>
      ${data.groups.length ? `<div class="mg-big">${data.groups.map((g) => `<div><b>${g.n}</b><span>${t("upI_" + g.item)}</span></div>`).join("")}</div>
      <table class="nc-tbl up-tbl"><tr><th>${t("upWhat")}</th><th>${t("ncPcs")}</th><th>${t("upEach")}</th><th>${t("upSum")}</th></tr>
        ${data.groups.map((g) => `<tr><td><b>${t("upI_" + g.item)}</b><br><span class="mini">${t("upWhy_" + g.item, { y: p.old_years })}</span></td><td>${g.n}</td><td>${money(g.price, p.currency)}</td><td><b>${money(g.sum, p.currency)}</b></td></tr>`).join("")}
        <tr class="up-total"><td colspan="3">${t("upTotal")}</td><td><b>${money(data.total, p.currency)}</b></td></tr></table>
      ${data.priced ? "" : `<p class="nc-sim">${t("upUnpriced")}</p>`}
      <h3>${t("upWhich")}</h3>
      <table class="nc-tbl nc-rooms"><tr><th>${t("pc")}</th><th>${t("room")}</th><th>${t("upWhat")}</th></tr>
        ${data.rows.map((r) => `<tr><td>${esc(r.pc)}</td><td>${esc(roomName(r.room))}</td><td>${t("upI_" + r.item)}${r.why.age ? ` · ${t("upAge", { n: r.why.age })}` : ""}${r.why.gb ? ` · ${r.why.gb} GB` : ""}</td></tr>`).join("")}</table>
      <p class="mini">${t("upNote")}</p>` : `<p class="mg-sum">${t("upNone")}</p>`}
    </article>`;
  }
  document.getElementById("upPrint").onclick = () => window.print();
  document.getElementById("upCsv").onclick = () => {
    if (!data) return;
    const rows = data.rows.map((r) => [r.pc, roomName(r.room), t("upI_" + r.item), data.prices[r.item] || ""]);
    download(`central_replacement_plan_${stamp()}.csv`, toCsv([t("pc"), t("room"), t("upWhat"), t("upEach")], rows));
  };
  const form = document.getElementById("upForm");
  if (form) form.onsubmit = async (e) => {
    e.preventDefault();
    const v = (k) => Number(document.getElementById("up_" + k).value || 0);
    const r = await api("/api/upgrade_plan/prices", { pc: v("pc"), drive: v("drive"), ssd: v("ssd"), ram: v("ram"), old_years: v("old_years") || 8,
      currency: document.getElementById("up_currency").value.trim() });
    document.getElementById("upMsg").textContent = r.ok ? t("saved") : t("upErr_" + (r.data?.error || "bad_price"));
    if (r.ok) load();
  };
  await load();
  return withFleet();
}
