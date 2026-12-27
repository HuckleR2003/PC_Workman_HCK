// Regular reviews in every page: the sidebar marks, the decision bar under the header, the bell and
// the "Highlighted reports" card. The rhythm and the history live in Central (/api/reviews);
// the Reports page shows the history and the settings.
import { lang, t } from "./i18n.js";
import { api, store } from "./store.js";
import { parse } from "./nav.js";
import { when } from "./when.js";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const listeners = new Set();
const seenSent = new Set();
let timer = null, barKey = "";

export const HREF_PAGE = { "#/dashboard": "overview", "#/deepmonitor": "deepmonitor", "#/fleet": "fleet", "#/problems": "problems", "#/rooms": "rooms" };
export const PAGE_HREF = { overview: "#/dashboard", deepmonitor: "#/deepmonitor", fleet: "#/fleet", problems: "#/problems", rooms: "#/rooms" };
const PAGE_KEY = { overview: "overview", deepmonitor: "deepmonitor", fleet: "fleetCenter", problems: "problems", rooms: "rooms" };
const EYE = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/></svg>';
export const STAR = '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2.5l2.9 6.2 6.6.7-5 4.5 1.4 6.6L12 17.1l-5.9 3.4 1.4-6.6-5-4.5 6.6-.7z"/></svg>';

export function onReviews(fn) { listeners.add(fn); if (store.reviews) fn(store.reviews); return () => listeners.delete(fn); }
export function setReviews(d) { store.reviews = d; listeners.forEach((fn) => fn(d)); paint(); }
export async function loadReviews() {
  const r = await api("/api/reviews");
  if (r.ok) setReviews(r.data);
  return store.reviews;
}
export function startReviews() {
  if (!timer) timer = setInterval(() => { if (document.querySelector(".sidebar")) loadReviews(); }, 15000);
  if (store.reviews) paint();
  loadReviews();
}

// -- names and texts
export function pageHref(pid) {
  if (!pid.startsWith("dash:")) return PAGE_HREF[pid] || "#/dashboard";
  const id = pid.slice(5), d = (store.dashboards?.mine || []).find((x) => x.id === id);
  return d?.place === "sidebar" ? `#/cat?c=${encodeURIComponent(id)}` : `#/dashboards?d=${encodeURIComponent(id)}`;
}
export function pageName(pid) {
  if (!pid) return "";
  if (pid.startsWith("dash:")) {
    const d = (store.dashboards?.mine || []).find((x) => x.id === pid.slice(5));
    return d ? d.name : pid.slice(5);
  }
  return t(PAGE_KEY[pid] || pid);
}
export function rhythmText(cfg) {
  const c = cfg?.cadence || "off";
  if (c === "custom") return t("rvEveryH", { n: cfg.hours });
  if (c === "monthly") return t("rvMonthly", { d: cfg.day });
  return t("rvCad_" + c);
}
export function commentText(c) { return typeof c === "string" ? c : c ? c[lang()] || c.en || "" : ""; }
export function verdictChip(e) {
  const k = e.verdict === "ok" ? "ok" : e.verdict === "problem" ? "bad" : "note";
  return `<span class="rv-v ${k}">${t("rvV_" + e.verdict)}</span>` + (e.auto ? `<span class="rv-v auto">${t("rvAuto")}</span>` : "");
}

export function currentPage(hash = location.hash) {
  const { path, params } = parse(hash);
  if (path === "dashboards") return params.get("d") && !params.get("edit") ? "dash:" + params.get("d") : null;
  if (path === "cat") return params.get("c") ? "dash:" + params.get("c") : null;
  if (path === "fleet" && params.get("pc")) return "fleet";
  return { dashboard: "overview", deepmonitor: "deepmonitor", fleet: "fleet", problems: "problems", rooms: "rooms" }[path] || null;
}
export const statusOf = (pid) => store.reviews?.pages.find((p) => p.id === pid) || null;
export const waiting = () => (store.reviews?.pages || []).filter((p) => p.due);

// -- everything on the shell that depends on the reviews
export function paint() {
  markSidebar();
  renderBar();
  paintBell();
}

// A page waiting for a look: a soft yellow line on the right; until it is opened, also a bar at the bottom.
export function markSidebar() {
  if (!store.reviews) return;
  document.querySelectorAll(".sidebar a[href]").forEach((a) => {
    const pid = a.dataset.dash ? "dash:" + a.dataset.dash : HREF_PAGE[a.getAttribute("href")];
    const st = pid ? statusOf(pid) : null;
    a.classList.toggle("rv-wait", !!st?.due);
    a.classList.toggle("rv-new", !!st?.due && !st.seen);
    const own = a.querySelector(".dn-name")?.textContent;      // my dashboards keep their name as the tooltip
    if (st?.due) { a.dataset.rvTip = "1"; a.title = (own ? own + ": " : "") + t(st.seen ? "rvWaitTip" : "rvNewTip", { r: rhythmText(st.cfg) }); }
    else if (a.dataset.rvTip) { delete a.dataset.rvTip; if (own) a.title = own; else a.removeAttribute("title"); }
  });
  // "Dashboards": the folded group shows that one of my dashboards waits
  const dn = document.getElementById("dnav");
  if (dn) dn.classList.toggle("rv-has", waiting().some((p) => p.id.startsWith("dash:")));
}

// The decision bar under the header: OK, Problem, or With a note... After the choice it goes away.
export function renderBar() {
  const el = document.getElementById("rvBar");
  if (!el) return;
  const pid = currentPage();
  const st = pid ? statusOf(pid) : null;
  if (!st || !st.due) { if (!el.hidden) { el.hidden = true; el.innerHTML = ""; barKey = ""; } return; }
  if (!st.seen && !seenSent.has(pid + st.since)) {
    seenSent.add(pid + st.since);
    api("/api/reviews/seen", { page: pid }).then((r) => { if (r.ok) setReviews(r.data); });
  }
  const sub = `${esc(rhythmText(st.cfg))} · ${t("rvSince", { when: when(st.since) })} · ${t(st.problems ? "rvOpenN" : "rvOpen0", { n: st.problems })}`;
  const key = [pid, st.since, lang()].join("|");
  if (key === barKey && !el.hidden) {          // same review: only the line under the title changes (a note being typed stays)
    const s = el.querySelector(".rv-l small");
    if (s && s.innerHTML !== sub) s.innerHTML = sub;
    return;
  }
  barKey = key;
  el.hidden = false;
  el.innerHTML = `<div class="rv-l"><span class="rv-ic">${EYE}</span><div title="${esc(t("rvTime", { page: pageName(pid) }))}"><b>${t("rvTime", { page: esc(pageName(pid)) })}</b>
      <small>${sub}</small></div></div>
    <div class="rv-acts" role="group" aria-label="${t("rvDecide")}">
      <button class="rv-btn ok" data-v="ok" title="${t("rvOkTip")}">${t("rvOk")}</button>
      <button class="rv-btn bad" data-v="problem" title="${t("rvBadTip")}">${t("rvBad")}</button>
      <button class="rv-btn note" data-v="note" title="${t("rvNoteTip")}">${t("rvNote")}</button></div>
    <div class="rv-pop" id="rvPop" hidden></div>`;
  el.querySelectorAll("[data-v]").forEach((b) => (b.onclick = () => (b.dataset.v === "note" ? openNote(pid) : decide(pid, b.dataset.v))));
}

function openNote(pid) {
  const pop = document.getElementById("rvPop");
  if (!pop) return;
  pop.hidden = false;
  pop.innerHTML = `<label class="rv-f"><span>${t("rvComment")} <small>${t("optional")}</small></span>
      <textarea id="rvText" maxlength="300" rows="3" placeholder="${t("rvCommentPh")}"></textarea></label>
    <label class="rv-chk"><input type="checkbox" id="rvHl"> <span><b>${t("rvHighlight")}</b><small>${t("rvHighlightSub")}</small></span></label>
    <div class="rv-pop-f"><button class="btn sm primary" id="rvSave">${t("rvSaveNote")}</button><button class="btn sm" id="rvCancel">${t("bCancel")}</button><span class="rv-err" id="rvErr" role="alert"></span></div>`;
  const ta = document.getElementById("rvText");
  ta.focus();
  const close = () => { pop.hidden = true; pop.innerHTML = ""; document.removeEventListener("keydown", onKey, true); };
  const onKey = (e) => { if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); close(); } };
  document.addEventListener("keydown", onKey, true);
  document.getElementById("rvCancel").onclick = close;
  document.getElementById("rvSave").onclick = async () => {
    const err = await decide(pid, "note", ta.value, document.getElementById("rvHl").checked);
    if (err) document.getElementById("rvErr").textContent = t("r_" + err);
    else document.removeEventListener("keydown", onKey, true);
  };
}

async function decide(pid, verdict, comment = "", highlight = false) {
  const r = await api("/api/reviews/decide", { page: pid, verdict, comment, highlight });
  if (!r.ok) {
    if (r.data.error === "not_due") { loadReviews(); return null; }
    return r.data.error || "net";
  }
  const el = document.getElementById("rvBar");
  if (el) { el.classList.add("rv-gone"); setTimeout(() => el.classList.remove("rv-gone"), 400); }
  setReviews(r.data);
  const entry = r.data.history[0];
  toast(t("rvSaved", { v: t("rvV_" + verdict), page: esc(pageName(pid)) }), entry ? `#/reports?entry=${entry.id}` : "#/reports");
  return null;
}

function toast(text, href) {
  document.querySelector(".rv-toast")?.remove();
  const el = document.createElement("div");
  el.className = "rv-toast";
  el.setAttribute("role", "status");
  el.innerHTML = `<span>${text}</span><a href="${href}">${t("rvEditThere")}</a>`;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 7000);
}

// -- the bell: what is worth a look, by the notification rules
export function bellCount() {
  const f = store.fleet;
  return (store.reviews?.bell.items.length || 0) + (f ? f.counts.crit : 0);
}

// The bell's number, and its name for a screen reader ("Notifications: 6 new", not a bare "6").
export function paintPip() {
  const pip = document.querySelector("[data-bell]");
  if (!pip) return;
  const n = bellCount();
  pip.textContent = n || ""; pip.style.display = n ? "" : "none";
  pip.setAttribute("aria-hidden", "true");
  document.getElementById("bellBtn")?.setAttribute("aria-label", n ? t("bellNew", { n }) : t("bpTitle"));
}

function paintBell() {
  paintPip();
  const pop = document.getElementById("bellPop");
  if (pop && !pop.hidden) pop.innerHTML = bellHtml();
}

export function bellHtml() {
  const r = store.reviews, f = store.fleet;
  if (!r) return `<p class="mini">${t("loading")}</p>`;
  const fresh = new Set(r.bell.items.map((x) => x.page));
  const w = waiting();
  const rows = w.map((p) => `<a class="bp-row" href="${pageHref(p.id)}"><span class="bp-dot ${fresh.has(p.id) ? "new" : ""}"></span>
      <span><b>${esc(pageName(p.id))}</b><small>${t("bpWaits", { when: when(p.since) })}</small></span></a>`).join("");
  const crit = f?.counts.crit ? `<a class="bp-row" href="#/problems"><span class="bp-dot crit"></span><span><b>${t("bpCrit", { n: f.counts.crit })}</b><small>${t("bpCritSub")}</small></span></a>` : "";
  const quiet = r.bell.quiet ? `<p class="bp-quiet">${t("bpQuiet", { to: r.bell.quiet_to, n: r.bell.held })}</p>` : "";
  return `<div class="bp-h"><b>${t("bpTitle")}</b><a href="#/reports?cfg=1&sec=notify">${t("bpRules")}</a></div>${quiet}
    ${rows || crit ? `<div class="bp-list">${crit}${rows}</div>` : `<p class="mini bp-empty">${t("bpNone")}</p>`}
    <div class="bp-f"><a href="#/reports?f=hl">${STAR} ${t("hlTitle", { n: r.highlighted.length })}</a><small>${t("bpRule_" + r.bell.rule, { n: r.bell.every_h })}</small></div>`;
}

export function bindBell() {
  const btn = document.getElementById("bellBtn"), pop = document.getElementById("bellPop");
  if (!btn || !pop) return;
  const close = () => { pop.hidden = true; btn.setAttribute("aria-expanded", "false"); document.removeEventListener("mousedown", outside, true); };
  const outside = (e) => { if (!pop.contains(e.target) && !btn.contains(e.target)) close(); };
  btn.onclick = async () => {
    if (!pop.hidden) return close();
    pop.hidden = false;
    btn.setAttribute("aria-expanded", "true");
    pop.innerHTML = bellHtml();
    document.addEventListener("mousedown", outside, true);
    const pages = (store.reviews?.bell.items || []).map((x) => x.page);
    if (pages.length) { const r = await api("/api/reviews/bell_seen", { pages }); if (r.ok) setReviews(r.data); }
  };
  pop.addEventListener("click", (e) => { if (e.target.closest("a")) close(); });
  pop.addEventListener("keydown", (e) => { if (e.key === "Escape") { close(); btn.focus(); } });
}

// -- "Highlighted reports (n)": an expandable card for Problems, Reports and the Overview
export function highlightedHtml({ open = false, limit = 5 } = {}) {
  const list = store.reviews?.highlighted || [];
  const items = list.slice(0, limit).map((e) => `<li><a href="#/reports?entry=${e.id}" title="${esc(pageName(e.page) + ": " + (commentText(e.comment) || t("hlNoComment")))}"><span class="hl-d">${when(e.at)}</span>
      <b>${esc(pageName(e.page))}</b>${verdictChip(e)}<span class="hl-c">${esc(commentText(e.comment)) || t("hlNoComment")}</span></a></li>`).join("");
  return `<details class="card hl-card" ${open ? "open" : ""}><summary title="${t("hlHint")}"><span class="hl-star">${STAR}</span>${t("hlTitle", { n: list.length })}<span class="hl-hint">${t("hlHint")}</span></summary>
    ${list.length ? `<ul class="hl-list">${items}</ul>${list.length > limit ? `<a class="hl-more" href="#/reports?f=hl">${t("hlAll", { n: list.length })} →</a>` : ""}` : `<p class="mini">${t("hlEmpty")}</p>`}</details>`;
}

// Keeps a highlighted card up to date in a page; returns the function that stops it.
export function mountHighlighted(el, opts) {
  if (!el) return () => {};
  let wasOpen = opts?.open ?? false;
  return onReviews(() => {
    const d = el.querySelector("details");
    if (d) wasOpen = d.open;
    el.innerHTML = highlightedHtml({ ...opts, open: wasOpen });
  });
}
