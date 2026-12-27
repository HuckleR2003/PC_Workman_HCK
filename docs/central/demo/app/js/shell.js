// Sidebar and header shared by every page after sign-in.
import { lang, placeName, roomName, setLang, t } from "./i18n.js";
import { fillIntro, help, installHelp } from "./help.js";
import { installSearchKey, openSearch } from "./palette.js";
import { api, loadDashboards, onDashboards, refreshStatus, setDashboards, store } from "./store.js";
import { back, backTarget, parse, trail } from "./nav.js";
import { contextMenu } from "./ctxmenu.js";
import { bindBell, markSidebar, paintPip, startReviews } from "./review.js";

export const I = {
  chat: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 5.5h16v10H9l-5 4z"/><path d="M8 9.5h8M8 12.5h5"/></svg>',
  globe: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.6 2.4 3.8 5.2 3.8 8.5s-1.2 6.1-3.8 8.5c-2.6-2.4-3.8-5.2-3.8-8.5S9.4 5.9 12 3.5z"/></svg>',
  outbox: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 13.5V19h16v-5.5M4 13.5l2.5-7h11l2.5 7M4 13.5h4.5l1 2h5l1-2H20"/><path d="M12 3v6M9.5 5.5 12 3l2.5 2.5"/></svg>',
  honey: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M8 3.5l3.5 2v4L8 11.5l-3.5-2v-4z"/><path d="M16 3.5l3.5 2v4L16 11.5l-3.5-2v-4z"/><path d="M12 12.5l3.5 2v4L12 20.5l-3.5-2v-4z"/></svg>',
  pulse: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 12h4l2.5-6 4 12 2.5-6H21"/></svg>',
  target: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".8" fill="currentColor"/></svg>',
  alert: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 3.5L21.5 20h-19z"/><path d="M12 10v4.5M12 17.2v.3"/></svg>',
  doc: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M6 3h8l4 4v14H6z"/><path d="M9 12h6M9 16h6"/></svg>',
  grid: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="4.5" rx="1.5"/><rect x="13.5" y="11" width="7" height="9.5" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/></svg>',
  seats: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="4" width="7" height="5" rx="1"/><rect x="14" y="4" width="7" height="5" rx="1"/><rect x="3" y="14" width="7" height="5" rx="1"/><rect x="14" y="14" width="7" height="5" rx="1"/></svg>',
  cog: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="3"/><path d="M12 2.8v2.6M12 18.6v2.6M2.8 12h2.6M18.6 12h2.6M5.5 5.5l1.8 1.8M16.7 16.7l1.8 1.8M5.5 18.5l1.8-1.8M16.7 7.3l1.8-1.8"/></svg>',
  net: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="9" y="3" width="6" height="5" rx="1"/><rect x="3" y="16" width="6" height="5" rx="1"/><rect x="15" y="16" width="6" height="5" rx="1"/><path d="M12 8v4M6 16v-4h12v4"/></svg>',
  flask: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M9.5 3h5M10.5 3v6L5 19.5A1.2 1.2 0 006 21h12a1.2 1.2 0 001-1.5L13.5 9V3"/><path d="M7.5 15h9"/></svg>',
  route: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="5" r="2"/><circle cx="18" cy="19" r="2"/><path d="M8 5h7.5a3.5 3.5 0 010 7h-7a3.5 3.5 0 000 7H16"/></svg>',
  user: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="8.5" r="4"/><path d="M4.5 20.5c1.5-4 4.3-5.5 7.5-5.5s6 1.5 7.5 5.5"/></svg>',
  sliders: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/></svg>',
  search: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>',
  bell: '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M6 16V11a6 6 0 0112 0v5l1.5 2h-15z"/><path d="M10 20.5h4"/></svg>',
  arrowL: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M19 12H5M11 6l-6 6 6 6"/></svg>',
  homeI: '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"><path d="M3.5 11L12 4l8.5 7M6 9.5V20h12V9.5"/></svg>',
  chev: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg>',
  plus: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
  star: '<svg width="16" height="16" viewBox="0 0 24 24" fill="#fff"><path d="M12 2.5l2.9 6.2 6.6.7-5 4.5 1.4 6.6L12 17.1l-5.9 3.4 1.4-6.6-5-4.5 6.6-.7z"/></svg>',
};

// Category icons (the sidebar, the gallery, the editor). Names match ICONS on the server.
const SV = (d) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
export const CI = {
  grid: I.grid,
  server: SV('<rect x="4" y="3.5" width="16" height="7" rx="1.5"/><rect x="4" y="13.5" width="16" height="7" rx="1.5"/><path d="M8 7h.01M8 17h.01M12 7h5M12 17h5"/>'),
  lab: SV('<rect x="3" y="4" width="18" height="11" rx="1.5"/><path d="M8 20h8M12 15v5"/>'),
  office: SV('<path d="M4 20V6.5L12 3l8 3.5V20"/><path d="M9 20v-5h6v5M8 9h.01M12 9h.01M16 9h.01"/>'),
  exam: SV('<path d="M7 3.5h7l4 4V20.5H7z"/><path d="M10 12l2 2 3.5-4"/>'),
  age: SV('<circle cx="12" cy="13" r="7.5"/><path d="M12 9v4l2.5 2M9 2.5h6"/>'),
  disk: SV('<ellipse cx="12" cy="6" rx="7.5" ry="2.8"/><path d="M4.5 6v12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8V6M4.5 12c0 1.5 3.4 2.8 7.5 2.8s7.5-1.3 7.5-2.8"/>'),
  star: SV('<path d="M12 3l2.7 5.6 6.1.8-4.5 4.2 1.1 6.1L12 16.8 6.6 19.7l1.1-6.1-4.5-4.2 6.1-.8z"/>'),
  temp: SV('<path d="M10 4a2 2 0 014 0v9.5a4 4 0 11-4 0z"/><path d="M12 10v6"/>'),
  pulse: I.pulse,
};

// The constant action bar, top right under the header: the same buttons in the same order on every
// page that has them (Edit, Duplicate, Export, Delete). Left of it: what the page is (built-in or yours).
// buttons: [{ id, label, title?, kind?: "primary"|"danger"|"ghost", href?, run? }]
export function setActions(left, buttons) {
  const el = document.getElementById("actRow");
  if (!el) return;
  if (!buttons || !buttons.length) { el.hidden = true; el.innerHTML = ""; return; }
  el.hidden = false;
  el.innerHTML = `<div class="act-l">${left || ""}</div><div class="act-bar" role="toolbar" aria-label="${t("actBar")}">${buttons.map((b) => b.href
    ? `<a class="btn sm ${b.kind || ""}" id="${b.id}" href="${b.href}" ${b.title ? `title="${esc(b.title)}"` : ""}>${b.label}</a>`
    : `<button class="btn sm ${b.kind || ""}" id="${b.id}" ${b.title ? `title="${esc(b.title)}"` : ""} ${b.disabled ? "disabled" : ""}>${b.label}</button>`).join("")}</div>`;
  buttons.forEach((b) => { if (b.run) document.getElementById(b.id).onclick = b.run; });
}

// The logo: PC Workman's red bars with the fleet between them. Small sizes use a simpler drawing.
export function logo(size = 34) {
  return `<img class="logo" src="assets/logo${size <= 32 ? "_small" : ""}.svg" width="${size}" height="${size}" alt="" aria-hidden="true">`;
}

const NAV = [
  ["overview", "#/dashboard", "honey", "overview"], "DASH", ["deep", "#/deepmonitor", "pulse", "deepmonitor"],
  ["fleet", "#/fleet", "target", "fleetCenter", "b-crit"], ["problems", "#/problems", "alert", "problems", "b-warn"],
  ["messages", "#/messages", "chat", "umNav", "b-msg"],
  ["reports", "#/reports", "doc", "reports"], ["rooms", "#/rooms", "seats", "rooms"], ["sites", "#/sites", "globe", "sitesTitle"],
];
const DNAV_KEY = "pcwc.dnav";

// "Dashboards": a highlighted entry with an arrow that opens "My dashboards" below it.
function dashNav(active) {
  const open = sessionStorage.getItem(DNAV_KEY) !== "0";
  return `<div class="dnav ${open ? "open" : ""}" id="dnav">
    <div class="dnav-row"><a href="#/dashboards" class="dnav-main ${active === "dash" ? "active" : ""}">${I.grid}<span>${t("dashboards")}</span></a>
      <button class="dnav-tog" id="dnavTog" aria-expanded="${open}" aria-controls="dnavSub" title="${t("myDashboards")}">${I.chev}</button></div>
    <div class="dnav-sub" id="dnavSub" role="group" aria-label="${t("myDashboards")}"></div></div>`;
}

export function fillDashNav() {
  const el = document.getElementById("dnavSub");
  if (!el) return;
  const { path, params } = parse(location.hash);
  const cur = path === "dashboards" ? params.get("d") : path === "cat" ? params.get("c") : null;
  const all = store.dashboards?.mine || [];
  const mine = all.filter((d) => d.place !== "sidebar");
  const cats = all.filter((d) => d.place === "sidebar");
  const cn = document.getElementById("catNav");
  if (cn) {
    cn.innerHTML = cats.map((d) => `<a href="#/cat?c=${d.id}" data-dash="${d.id}" class="cat-a ${cur === d.id ? "active" : ""}" title="${esc(d.name)}">${CI[d.icon] || CI.grid}<span class="dn-name">${esc(d.name)}</span><span class="dn-n">${d.pcs.length}</span></a>`).join("")
      + `<a href="#/templates" class="dn-new cat-new">${I.plus}<span>${t(cats.length ? "catAdd" : "catAddFirst")}</span></a>`;
    cn.querySelectorAll("[data-dash]").forEach((a) => a.addEventListener("contextmenu", (e) => { e.preventDefault(); dashMenu(a.dataset.dash, e.clientX, e.clientY); }));
  }
  el.innerHTML = `<div class="dnav-h">${t("myDashboards")}</div>` +
    mine.map((d) => `<a href="#/dashboards?d=${d.id}" data-dash="${d.id}" class="${cur === d.id ? "active" : ""}" title="${esc(d.name)}"><span class="dn-dot"></span><span class="dn-name">${esc(d.name)}</span><span class="dn-n">${d.pcs.length}</span></a>`).join("") +
    `<a href="#/dashboards?edit=new" class="dn-new">${I.plus}<span>${t("newDashboard")}</span></a>`;
  markSidebar();
  el.querySelectorAll("[data-dash]").forEach((a) => a.addEventListener("contextmenu", (e) => {
    e.preventDefault();
    dashMenu(a.dataset.dash, e.clientX, e.clientY);
  }));
}

// Right click on one of my dashboards: open, edit, move, delete (delete asks first, on its page).
export function dashMenu(id, x, y) {
  const move = async (step) => { const r = await api("/api/dashboards/move", { id, step }); if (r.data.mine) setDashboards(r.data); };
  const d = (store.dashboards?.mine || []).find((x) => x.id === id);
  const open = d?.place === "sidebar" ? `#/cat?c=${id}` : `#/dashboards?d=${id}`;
  contextMenu(x, y, [
    { label: t("ctxOpen"), run: () => (location.hash = open) },
    { label: t("dbEdit"), run: () => (location.hash = `#/dashboards?edit=${id}`) },
    { label: t("acDuplicate"), run: () => (location.hash = `#/dashboards?edit=new&dup=${id}`) },
    { label: t("acExport"), run: () => import("./catalog.js").then((c) => c.exportItems([id], [])) },
    "-",
    { label: t("ctxUp"), run: () => move(-1) },
    { label: t("ctxDown"), run: () => move(1) },
    "-",
    { label: t("dbDelete") + "...", danger: true, run: () => (location.hash = `${open}&del=1`) },
  ]);
}
onDashboards(() => { fillDashNav(); refreshTrail(); });

export const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const SETUP = [["central", "#/central", "cog", "centralSettings"], ["guides", "#/guides", "route", "gdNav"], ["network", "#/network", "net", "network"], ["tests", "#/tests", "flask", "tests", "b-grey"]];

export function crumbsHtml() {
  return trail().map((c, i, all) => {
    const last = i === all.length - 1;
    const label = c.home ? `${I.homeI}<span class="sr">${t("home")}</span>` : c.label;
    // Earlier steps may shrink to "…" on a narrow header (full name as the tooltip); the current page never does.
    const tip = ` title="${c.home ? t("home") : esc(c.label)}"`;
    const el = c.hash && !last ? `<a href="${c.hash}"${tip}>${label}</a>` : `<span${last ? ' aria-current="page"' : tip}>${label}</span>`;
    return el + (last ? "" : '<i class="sep" aria-hidden="true">›</i>');
  }).join("");
}

export function backHtml() {
  const b = backTarget();
  return `<button class="backbtn" id="backBtn" title="${t("back")} (Alt+←)">${I.arrowL}<span><b>${t("back")}</b><small>${t("backTo", { x: b.label })}</small></span></button>`;
}

// Renders the shell and returns the content element of the page.
// `crumb` is kept for old callers; breadcrumbs now come from routes.json.
let licListening = false;
// "Licensed to: <organisation>" from the licence Central runs on (none before activation).
export function licText() {
  const org = store.status?.licence?.organisation;
  return org ? t("licensedTo", { org }) : "";
}

export function shell(active, crumb, title) {
  const a = (id, href, icon, key, badge) => `<a href="${href}" class="${active === id ? "active" : ""}">${I[icon]}<span>${t(key)}</span>${badge ? `<span class="badge ${badge}" data-badge="${badge}"></span>` : ""}</a>`;
  const size = store.status?.fleet?.size ?? "";
  document.getElementById("app").innerHTML = `
  <div class="app">
    <aside class="sidebar" id="sideNav">
      <a class="brand" href="#/dashboard">${logo(36)}<div><b>PC Workman Central</b><span>${t("productSub")}</span></div></a>
      <div class="side-site"><div><small>${t("site")}</small>${esc(placeName())} · ${size} ${t("pcs")}</div><span class="sim-pill">${t("simulated")}</span><small class="side-lic" id="sideLic">${licText()}</small></div>
      <div class="nav-label">${t("navMain")}</div>
      <nav class="nav">${NAV.map((n) => (n === "DASH" ? dashNav(active) : a(...n))).join("")}</nav>
      <div class="nav-label cat-label" style="margin-top:8px">${t("myCategories")}</div>
      <nav class="nav cat-nav" id="catNav" aria-label="${t("myCategories")}"></nav>
      <div class="nav-label setup-label" style="margin-top:8px">${t("navSetup")}</div>
      <nav class="nav">${SETUP.map((n) => a(...n)).join("")}</nav>
      <div class="side-spacer"></div>
      <div class="side-bottom">
        <nav class="nav">${a("outbox", "#/outbox", "outbox", "outboxTitle", "b-out")}${a("account", "#/account", "user", "account")}${a("app", "#/settings", "sliders", "appSettings")}</nav>
        <a class="support" href="#/support"><div class="star">${I.star}</div><div><b>${t("support")}</b><span>${t("supportSub")}</span></div></a>
      </div>
    </aside>
    <section class="main">
      <header class="header">
        <div class="h-left"><button class="icon-btn nav-toggle" id="navToggle" type="button" aria-label="${t("navMenu")}" aria-expanded="false" aria-controls="sideNav">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg></button>${backHtml()}<div><nav class="crumbs" aria-label="breadcrumbs">${crumbsHtml()}</nav><h1>${title}</h1></div></div>
        <div class="live-pill" id="livePill"></div>
        <div class="h-right">
          <span class="lic-pill" id="licPill" title="${esc(licText())}" ${licText() ? "" : "hidden"}>${esc(licText())}</span>
          ${store.status?.demo ? `<span class="demo-pill">${t("demoLabel")}</span>` : ""}
          <button class="search" id="searchBtn" type="button" title="${t("srTitle")} (Ctrl K)">${I.search}<span>${t("search")}</span><kbd>Ctrl K</kbd></button>
          <div class="bell-wrap"><button class="icon-btn" id="bellBtn" aria-haspopup="true" aria-expanded="false" aria-controls="bellPop" title="${t("bpTitle")}">${I.bell}<span class="pip" data-bell></span></button>
            <div class="bell-pop" id="bellPop" hidden role="dialog" aria-label="${t("bpTitle")}"></div></div>
          <div class="lang"><span data-lang="en" class="${lang() === "en" ? "on" : ""}" aria-pressed="${lang() === "en"}" lang="en">EN</span><span data-lang="pl" class="${lang() === "pl" ? "on" : ""}" aria-pressed="${lang() === "pl"}" lang="pl">PL</span></div>
          <div class="av-wrap"><button class="avatar ${store.status?.acting ? "viewer" : ""}" id="avBtn" type="button" aria-haspopup="true" aria-expanded="false"
            aria-label="${esc(t("avLabel", { name: store.status?.acting ? store.status.acting.name : "admin" }))}" title="${esc(store.status?.acting ? store.status.acting.name : "admin")}">${esc((store.status?.acting?.name || "admin").slice(0, 1).toUpperCase())}</button>
            <div class="av-pop" id="avPop" hidden role="menu"></div></div>
        </div>
      </header>
      ${store.status?.demo ? `<div class="demo-strip" aria-hidden="true">${t("demoLabel")}</div>` : ""}
      ${viewerBar()}
      <div class="page-intro" id="pageIntro" hidden></div>
      <div class="rv-bar" id="rvBar" hidden></div>
      <div class="act-row" id="actRow" hidden></div>
      <main class="content" id="content"></main>
      <div class="nav-scrim" id="navScrim"></div>
      <footer class="print-lic" id="printLic">${esc(licText())}${licText() ? " · " : ""}PC Workman Central</footer>
    </section>
  </div>`;
  document.querySelectorAll("[data-lang]").forEach((el) => { el.addEventListener("click", () => { setLang(el.dataset.lang); window.dispatchEvent(new HashChangeEvent("hashchange")); }); keyClick(el); });
  document.getElementById("backBtn").addEventListener("click", back);
  bindNarrowNav();
  document.getElementById("dnavTog").addEventListener("click", () => {
    const d = document.getElementById("dnav"), open = !d.classList.contains("open");
    d.classList.toggle("open", open);
    document.getElementById("dnavTog").setAttribute("aria-expanded", open);
    sessionStorage.setItem(DNAV_KEY, open ? "1" : "0");
  });
  fillDashNav();
  fillIntro();
  if (!licListening) {                         // a licence file loaded: the name in the header, the sidebar and on prints
    licListening = true;
    document.addEventListener("pcwc-licence", async () => {
      await refreshStatus();
      const s = licText(), pill = document.getElementById("licPill");
      if (pill) { pill.textContent = s; pill.title = s; pill.hidden = !s; }
      const side = document.getElementById("sideLic"); if (side) side.textContent = s;
      const pr = document.getElementById("printLic"); if (pr) pr.textContent = (s ? s + " · " : "") + "PC Workman Central";
    });
  }
  installHelp();
  installSearchKey();
  document.getElementById("searchBtn").onclick = () => openSearch();
  bindAvatar();
  if (!shell.roToast) {
    shell.roToast = true;
    window.addEventListener("pcw-readonly", () => toast(t("vbBlocked")));
    window.addEventListener("pcw-save-failed", () => toast(t("saveFailed")));
    const aside = store.status?.set_aside || [];
    if (aside.length) toast(t("setAsideT", { files: aside.map((x) => x.kept_as).join(", ") }));
  }
  document.body.classList.toggle("viewer", !!store.status?.acting);
  document.body.classList.toggle("caretaker", store.status?.acting?.role === "caretaker");
  document.getElementById("vbBack")?.addEventListener("click", () => actAs("admin"));
  if (!store.dashboards && store.status?.licence?.server_live && !shell.loading) {
    shell.loading = true;
    loadDashboards().finally(() => (shell.loading = false));
  }
  renderLive();
  updateBadges();
  bindBell();
  if (store.status?.licence?.server_live) startReviews();
  return document.getElementById("content");
}

// Below 1280 px the sidebar is a drawer: the menu button opens it, a link, the dimmed page or Escape closes it.
function bindNarrowNav() {
  const btn = document.getElementById("navToggle"), side = document.getElementById("sideNav");
  const set = (open) => {
    document.body.classList.toggle("nav-open", open);
    btn.setAttribute("aria-expanded", open);
    // The drawer is still hidden on this frame (it slides in), so focus moves on the next ones.
    if (open) requestAnimationFrame(() => requestAnimationFrame(() => side.querySelector("a.active, a")?.focus()));
  };
  btn.onclick = () => set(!document.body.classList.contains("nav-open"));
  document.getElementById("navScrim").onclick = () => set(false);
  side.addEventListener("click", (e) => { if (e.target.closest("a[href]")) set(false); });
  if (!bindNarrowNav.keys) {
    bindNarrowNav.keys = true;
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && document.body.classList.contains("nav-open")) { document.body.classList.remove("nav-open"); const b = document.getElementById("navToggle"); b?.setAttribute("aria-expanded", "false"); b?.focus(); } });
  }
  document.body.classList.remove("nav-open");
}

// Something drawn as a chip or a row that reacts to a click: the keyboard reaches it too (Tab, then Enter or Space).
export function keyClick(el, role = "button") {
  el.tabIndex = 0;
  if (role && !el.getAttribute("role")) el.setAttribute("role", role);
  el.addEventListener("keydown", (e) => {
    if ((e.key === "Enter" || e.key === " ") && e.target === el) { e.preventDefault(); el.click(); }
  });
  return el;
}

export function toast(text) {
  document.querySelector(".toast")?.remove();
  const el = document.createElement("div");
  el.className = "toast";
  el.setAttribute("role", "status");
  el.textContent = text;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 4200);
}

// "View as": a teacher (Viewer) sees only their rooms and cannot change anything. Simulated sign-in.
function viewerBar() {
  const a = store.status?.acting;
  if (!a) return "";
  return `<div class="viewer-bar" role="status"><b>${t("vbAs", { name: esc(a.name) })}</b>
    <span>${t("vbText", { rooms: a.rooms.map((r) => esc(roomName(r))).join(", ") })}</span><span class="sim-pill">${t("simulated")}</span>
    <button class="btn sm" id="vbBack">${t("vbBack")}</button></div>`;
}
export async function actAs(user) {
  const r = await api("/api/demo/act_as", { user });
  if (!r.ok) return r;
  if (r.data.signed_out) {             // a teacher's own sign-in ends in this browser only
    await refreshStatus();
    window.dispatchEvent(new Event("pcwc:locked"));
    return r;
  }
  store.status = { ...store.status, acting: r.data.acting };
  store.fleet = null;
  location.hash = "#/dashboard";
  window.dispatchEvent(new HashChangeEvent("hashchange"));
  return r;
}
function bindAvatar() {
  const btn = document.getElementById("avBtn"), pop = document.getElementById("avPop");
  if (!btn) return;
  const close = () => { pop.hidden = true; btn.setAttribute("aria-expanded", "false"); };
  btn.onclick = async (e) => {
    e.stopPropagation();
    if (!pop.hidden) return close();
    const a = store.status?.acting;
    const acc = await api("/api/account");
    const viewers = acc.ok && acc.data.users ? acc.data.users.filter((u) => u.role === "viewer" || u.role === "caretaker") : [];
    pop.innerHTML = `<div class="av-who"><b>${esc(a ? a.name : store.status?.who || "admin")}</b><span class="mini">${a ? t("vbRole") : t("avAdmin")}</span></div>
      ${a ? `<button role="menuitem" class="av-it" data-as="admin">${t("vbBack")}</button>` : ""}
      ${!a ? `<div class="av-sec">${t("avViewAs")} ${help("viewer")}</div>` + (viewers.length ? viewers.map((u) => `<button role="menuitem" class="av-it" data-as="${esc(u.id)}">${esc(u.name)}
        <span class="mini">${u.rooms.map((r) => esc(roomName(r))).join(", ")}</span></button>`).join("") : `<a role="menuitem" class="av-it" href="#/account">${t("avNoViewer")}</a>`) : ""}
      <div class="av-sep"></div>
      <a role="menuitem" class="av-it" href="#/account">${t("account")}</a>
      <a role="menuitem" class="av-it" href="#/outbox">${t("outboxTitle")}</a>
      <a role="menuitem" class="av-it" href="#/settings">${t("appSettings")}</a>
      <button role="menuitem" class="av-it" id="avSearch">${t("srTitle")} <kbd>Ctrl K</kbd></button>
      <div class="av-sep"></div>
      <button role="menuitem" class="av-it" id="avLock">🔒 ${t("slNow")} <kbd>Ctrl Shift L</kbd></button>
      <button role="menuitem" class="av-it" id="avWall">${t("lkWall")}</button>`;
    pop.hidden = false;
    btn.setAttribute("aria-expanded", "true");
    pop.querySelectorAll("[data-as]").forEach((b) => (b.onclick = () => { close(); actAs(b.dataset.as); }));
    pop.querySelectorAll("a").forEach((x) => x.addEventListener("click", close));
    pop.querySelector("#avSearch").onclick = () => { close(); openSearch(); };
    pop.querySelector("#avLock").onclick = async () => { close(); (await import("./views/lock.js")).lockNow(); };
    pop.querySelector("#avWall").onclick = async () => { close(); (await import("./views/lock.js")).lockNow("wall"); };
    pop.querySelector(".av-it")?.focus();
  };
  document.addEventListener("click", (e) => { if (!pop.hidden && !e.target.closest(".av-wrap")) close(); });
  pop.addEventListener("keydown", (e) => { if (e.key === "Escape") { close(); btn.focus(); } });
}

// Breadcrumbs and Back again, once names they use (dashboards) have arrived.
export function refreshTrail() {
  const c = document.querySelector(".crumbs");
  if (c) c.innerHTML = crumbsHtml();
  const s = document.querySelector("#backBtn small");
  if (s) s.textContent = t("backTo", { x: backTarget().label });
}

export function renderLive() {
  const el = document.getElementById("livePill");
  if (!el || !store.status) return;
  const lic = store.status.licence;
  const grace = lic.status === "grace";
  if (!lic.server_live) {   // locked main window: the server is not live yet
    el.className = "live-pill waiting";
    el.innerHTML = `<span class="dot"></span><span>${t("needCheck")}</span>`;
    return;
  }
  el.className = "live-pill" + (grace ? " grace" : "");
  el.innerHTML = `<span class="dot"></span><b>${t("live")}</b><span class="url">${store.status.live_url}</span>` +
    (grace ? `<span class="grace-tag">${t("graceTag", { d: lic.grace_days_left })}</span>` : `<span class="copy" id="copyLive">${t("copy")}</span>`);
  const c = document.getElementById("copyLive");
  if (c) { c.onclick = () => { navigator.clipboard?.writeText(store.status.live_url).catch(() => {}); c.textContent = t("copied"); }; keyClick(c); }
}

export function updateBadges() {
  const f = store.fleet;
  if (!f) return;
  const v = { "b-crit": f.counts.crit, "b-warn": f.ops ? f.ops.todo : f.counts.warn + f.counts.crit, "b-grey": f.waiting?.length ?? f.counts.grey,
    "b-out": store.outboxAttention || 0, "b-msg": f.usermsg_unread || 0 };
  document.querySelectorAll("[data-badge]").forEach((el) => { const n = v[el.dataset.badge]; el.textContent = n || ""; el.style.display = n ? "" : "none"; });
  paintPip();
}
