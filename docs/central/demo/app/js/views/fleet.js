// Fleet Center, tab "Status and details": the PCs behind a clicked colour, with a reason each.
// Everything on screen lives in the address: state, room, model, group, search, sort, columns, PC.
// So Back, a copied link and a saved view all open the same table.
import { lang, linkText, reasonText, roomName, stateLabel, t, todoText } from "../i18n.js";
import { api, loadDashboards, onDashboards, onFleet, outPlanText, startPolling, store } from "../store.js";
import { esc, keyClick, refreshTrail, shell, updateBadges } from "../shell.js";
import { replaceQuiet } from "../nav.js";
import { dur, when } from "../when.js";
import { copyText, download, stamp, toCsv } from "../csv.js";
import { shareBar } from "../sharebar.js";
import { fleetMoreView, tabsHtml } from "./fleet_more.js";

const SEV = { crit: 3, warn: 2, grey: 1, ok: 0 };
// Extra columns an admin can switch on; each one sorts.
export const EXTRA = {
  model: { h: "model", v: (m) => m.model },
  cpu: { h: "pCpu", v: (m) => num(m, m.cpu), u: "%" },
  ram: { h: "pRam", v: (m) => num(m, m.ram), u: "%" },
  temp: { h: "pCpuT", v: (m) => num(m, m.cpu_temp), u: " °C" },
  gpu: { h: "pGpu", v: (m) => num(m, m.gpu), u: "%" },
  disk: { h: "pDisk", v: (m) => num(m, m.disk), u: "%" },
  uptime: { h: "pUp", v: (m) => num(m, m.uptime_h), fmt: (v) => (v >= 24 ? `${Math.floor(v / 24)} d ${v % 24} h` : `${v} h`) },
  score: { h: "pScore", v: (m) => num(m, m.score) },
  agent: { h: "agTitle", v: (m) => t("agent_" + m.agent) },
};
const num = (m, v) => (m.paired && m.online ? v : null);
const SORTS = {
  state: (m) => SEV[m.state], pc: (m) => m.id, room: (m) => m.room + String(m.seat).padStart(3, "0"),
  since: (m) => (m.issues[0]?.since_at ? -m.issues[0].since_at : null),
  ...Object.fromEntries(Object.entries(EXTRA).map(([k, c]) => [k, c.v])),
};

const CONN = ["live", "stale", "offline", "never"];

export function fleetView(params) {
  const P = new URLSearchParams(params);
  if (["out", "inv", "events", "access"].includes(P.get("tab"))) return fleetMoreView(P);
  const content = shell("fleet", t("fcCrumb"), t("fcTitle"));
  const from = P.get("from");
  const query = () => P.toString().replace(/\+/g, "%20");
  const quiet = () => { replaceQuiet("#/fleet" + (query() ? "?" + query() : "")); refreshTrail(); bar?.refresh(); };
  // Filters change in place (no extra Back step); picking a PC is a step (Back returns to the list).
  const set = (k, v) => {
    v ? P.set(k, v) : P.delete(k);
    if (k === "pc") { location.hash = "#/fleet?" + query(); return; }
    quiet(); update(store.fleet);
  };

  content.innerHTML = `
  <div class="fc">
    ${tabsHtml("")}
    <div class="filters" id="filters"></div>
    <div class="filters fc-tools">
      <input type="search" id="fq" class="fc-search" placeholder="${t("fcSearch")}" aria-label="${t("fcSearch")}" value="${esc(P.get("q") || "")}">
      <span class="fc-rooms" id="rooms"></span>
      <div class="cols-wrap"><button class="btn sm" id="colsBtn" aria-expanded="false">${t("colsBtn")}</button><div class="cols-menu" id="colsMenu" hidden></div></div>
      <button class="btn sm" id="denseBtn" type="button" aria-pressed="${P.get("dense") === "1"}" title="${t("fcDenseTip")}">${t("fcDense")}</button>
      <span class="mini" id="shown"></span>
    </div>
    <div id="share"></div>
    <p class="links-line" id="links" hidden></p>
    <div class="fc-sel" id="selBar" role="region" aria-label="${t("fcSelTitle")}" hidden></div>
    <div class="fc-grid">
      <div class="card scroll"><table class="tbl sortable" id="tbl"></table></div>
      <div class="card" id="detail"></div>
    </div>
  </div>`;

  let rowsNow = [];
  let bar = null;
  const picked = new Set();             // rows ticked for a bulk action (not in the address: a choice of the moment)
  const trends = new Map();             // PC -> {at, data}: the small 24 h trend in each row, asked for every 5 minutes
  let linkKey = "";
  const dense = () => P.get("dense") === "1";
  document.querySelector(".fc").classList.toggle("dense", dense());
  document.getElementById("denseBtn").onclick = (e) => { set("dense", dense() ? "" : "1"); e.currentTarget.setAttribute("aria-pressed", String(dense())); document.querySelector(".fc").classList.toggle("dense", dense()); };
  bar = shareBar(document.getElementById("share"), { route: "fleet", query: () => query(), csv: () => csvOf(rowsNow) });

  const fq = document.getElementById("fq");
  fq.oninput = () => { clearTimeout(fq.t); fq.t = setTimeout(() => set("q", fq.value.trim()), 180); };
  fq.onkeydown = (e) => { if (e.key === "Escape" && fq.value) { e.stopPropagation(); fq.value = ""; set("q", ""); } };
  const colsBtn = document.getElementById("colsBtn"), colsMenu = document.getElementById("colsMenu");
  colsBtn.onclick = () => { colsMenu.hidden = !colsMenu.hidden; colsBtn.setAttribute("aria-expanded", String(!colsMenu.hidden)); drawCols(); };
  const closeCols = (e) => { if (!colsMenu.hidden && !e.target.closest(".cols-wrap")) { colsMenu.hidden = true; colsBtn.setAttribute("aria-expanded", "false"); } };
  document.addEventListener("click", closeCols);
  const cols = () => (P.get("cols") || "").split(".").filter((c) => EXTRA[c]);
  function drawCols() {
    const on = new Set(cols());
    colsMenu.innerHTML = `<div class="mini">${t("colsHint")}</div>` + Object.entries(EXTRA).map(([k, c]) =>
      `<label><input type="checkbox" data-col="${k}" ${on.has(k) ? "checked" : ""}> ${t(c.h)}</label>`).join("");
    colsMenu.querySelectorAll("[data-col]").forEach((cb) => (cb.onchange = () => {
      const next = Object.keys(EXTRA).filter((k) => (k === cb.dataset.col ? cb.checked : on.has(k)));
      on.clear(); next.forEach((k) => on.add(k));
      set("cols", next.join("."));
    }));
  }

  // Listen last: with data already in the store, update() runs at once and needs everything above.
  const unsub = onFleet(update);
  const offD = P.get("group") ? onDashboards(() => store.fleet && update(store.fleet)) : () => {};
  if (P.get("group") && !store.dashboards) loadDashboards();
  startPolling();

  function filtered(f) {
    const state = P.get("state") || "", cat = P.get("cat") || "", model = P.get("model") || "", room = P.get("room") || "";
    const conn = CONN.includes(P.get("conn")) ? P.get("conn") : "";
    const g = P.get("group") && store.dashboards?.mine.find((d) => d.id === P.get("group"));
    const inGroup = g ? new Set(g.pcs) : null;
    const q = (P.get("q") || "").toLowerCase();
    const base = f.machines.filter((m) => (!inGroup || inGroup.has(m.name)) && (!model || m.model === model) && (!room || m.room === room));
    const rows = base.filter((m) => !state || (cat ? m.categories[cat] : m.state) === state).filter((m) => !conn || m.agent === conn).filter((m) => !q || haystack(m).includes(q));
    const [sk, sd] = (P.get("sort") || "").split(".");
    if (SORTS[sk]) {
      const dir = sd === "asc" ? 1 : -1;
      rows.sort((a, b) => {
        const x = SORTS[sk](a), y = SORTS[sk](b);
        if (x == null || y == null) return x == null && y == null ? a.id - b.id : x == null ? 1 : -1;   // empty cells last
        return (x < y ? -1 : x > y ? 1 : 0) * dir || a.id - b.id;
      });
    }
    return { rows, base, g, state, cat, model, room, conn };
  }

  function update(f) {
    updateBadges();
    const { rows, base, g, state, cat, model, room, conn } = filtered(f);
    rowsNow = rows;
    const cnt = base.reduce((c, m) => (c[m.state]++, c), { ok: 0, warn: 0, crit: 0, grey: 0 });
    const stateChip = (s) => `<span class="chip st-${s} ${state === s ? "on" : ""}" data-state="${s}" role="button" tabindex="0">${s ? stateLabel(s) + " · " + cnt[s] : t("anyState")}</span>`;
    document.getElementById("filters").innerHTML =
      `<span class="mini">${t("filter")}</span>${["", "ok", "warn", "crit", "grey"].map(stateChip).join("")}` +
      `<span class="fc-conn"><span class="mini">${t("connTitle")}</span>${CONN.map((k) => { const n = base.filter((m) => m.agent === k).length;
        return `<span class="chip conn-${k} ${conn === k ? "on" : ""}" data-conn="${k}" role="button" tabindex="0" title="${t("agentWhy_" + k)}"><span class="dot"></span>${t("agent_" + k)} · ${n}</span>`; }).join("")}</span>` +
      (g ? `<span class="chip on grp" data-x="group">${t("dbGroupFilter")}: ${esc(g.name)} · ${g.pcs.length} ✕</span>` : "") +
      (model ? `<span class="chip on" data-x="model">${t("model")}: ${esc(model)} ✕</span>` : "") +
      (cat ? `<span class="chip on" data-x="cat">${t("category")}: ${t("cat_" + cat)} ✕</span>` : "") +
      (from ? `<span class="mini came">${t("cameFrom", { src: from === "dm" ? t("srcDm") : t("srcDash") })}</span>` : "");
    document.querySelectorAll("[data-state]").forEach((el) => { el.onclick = () => set("state", el.dataset.state); el.onkeydown = (e) => e.key === "Enter" && el.click(); });
    document.querySelectorAll("[data-x]").forEach((el) => (el.onclick = () => set(el.dataset.x, "")));
    document.querySelectorAll("[data-conn]").forEach((el) => { el.onclick = () => set("conn", conn === el.dataset.conn ? "" : el.dataset.conn); el.onkeydown = (e) => e.key === "Enter" && el.click(); });
    const rooms = [...new Set(f.machines.map((m) => m.room))];
    document.getElementById("rooms").innerHTML = ["", ...rooms].map((r) => `<span class="chip ${room === r ? "on" : ""}" data-room="${r}" role="button" tabindex="0">${r ? roomName(r) : t("allRooms")}</span>`).join("");
    document.querySelectorAll("[data-room]").forEach((el) => { el.onclick = () => set("room", el.dataset.room); el.onkeydown = (e) => e.key === "Enter" && el.click(); });
    document.getElementById("shown").textContent = t("fcShown", { n: rows.length, all: f.machines.length });

    const extra = cols();
    const [sk, sd] = (P.get("sort") || "").split(".");
    const th = (k, label, sortable = true) => `<th ${sortable ? `data-k="${k}" tabindex="0" aria-sort="${sk === k ? (sd === "asc" ? "ascending" : "descending") : "none"}"` : ""} class="${sk === k ? sd || "desc" : ""}">${label}</th>`;
    const tbl = document.getElementById("tbl");
    const nn = !extra.length;    // with columns of their own, "its normal / now" would repeat the same numbers
    document.querySelector(".fc-grid").classList.toggle("wide", !nn);
    const head = `<tr><th class="ck"><input type="checkbox" id="ckAll" aria-label="${t("fcSelAll")}" ${rows.length && rows.every((m) => picked.has(m.name)) ? "checked" : ""}></th>${th("state", t("state"))}${th("pc", t("pc"))}${th("room", t("room"))}${extra.map((k) => th(k, t(EXTRA[k].h))).join("")}<th>${t("why")}</th><th class="tr-h" title="${t("fcTrendTip")}">${t("fcTrend")}</th>${nn ? `<th>${t("norm")}</th><th>${t("now")}</th>` : ""}${th("since", t("since"))}</tr>`;
    const pc = P.get("pc") || "";
    if (!rows.length) { tbl.innerHTML = head + `<tr><td class="empty" colspan="${(nn ? 9 : 7) + extra.length}">${t("noRows")}</td></tr>`; }
    else {
      tbl.innerHTML = head + rows.map((m) => {
          const issues = cat ? m.issues.filter((i) => i.category === cat || cat === "overall") : m.issues;
          const i0 = issues[0];
          const ex = [m.maint ? t("rmMaint") : "", m.learning_day ? t("learnLong", { d: m.learning_day }) : "", m.agent === "stale" ? t("agent_stale") : ""].filter(Boolean).join(" · ");
          const why = whyText(m, issues) + (ex && m.online && m.paired ? `<small class="sub2">${ex}</small>` : "");
          const xcells = extra.map((k) => { const c = EXTRA[k], v = c.v(m); return `<td class="num">${v == null ? "" : c.fmt ? c.fmt(v) : esc(v) + (c.u || "")}</td>`; }).join("");
          return `<tr class="${m.name === pc ? "sel" : ""}${picked.has(m.name) ? " picked" : ""}" data-pc="${m.name}"><td class="ck"><input type="checkbox" data-ck="${m.name}" aria-label="${t("fcSelOne", { pc: m.name })}" ${picked.has(m.name) ? "checked" : ""}></td><td><span class="pillst ${m.state}">${stateLabel(m.state, m)}</span></td><td><b>${m.name}</b></td><td>${roomName(m.room)}</td>${xcells}
            <td class="why">${why}</td><td class="trend"><span class="spark" data-spark="${m.name}" data-k="${trendKey(m, issues)}">${spark(trends.get(m.name)?.data, trendKey(m, issues))}</span></td>${nn ? `<td class="num">${i0?.normal ?? (m.paired ? "-" : "")}</td><td class="num"><b class="now-${m.state}">${i0 && i0.now != null ? i0.now + (i0.unit || "") : (m.paired ? "-" : "")}</b></td>` : ""}<td class="num">${i0 ? since(i0, f) : ""}</td></tr>`;
        }).join("");
      tbl.querySelectorAll("[data-pc]").forEach((tr) => {
        tr.onclick = (e) => { if (e.target.closest(".ck")) return; if (tr.dataset.pc !== pc) set("pc", tr.dataset.pc); };
        keyClick(tr, null);          // Tab to a row, Enter opens that PC (the checkbox keeps its own Space)
      });
    }
    tbl.querySelectorAll("[data-ck]").forEach((cb) => (cb.onchange = () => { cb.checked ? picked.add(cb.dataset.ck) : picked.delete(cb.dataset.ck); cb.closest("tr").classList.toggle("picked", cb.checked); selBar(f); }));
    const all = document.getElementById("ckAll");
    if (all) all.onchange = () => { rows.forEach((m) => (all.checked ? picked.add(m.name) : picked.delete(m.name))); update(f); };
    for (const n of [...picked]) if (!f.byName[n]) picked.delete(n);
    selBar(f);
    links(rows);
    loadTrends(rows);
    tbl.querySelectorAll("th[data-k]").forEach((h) => {
      const go = () => { const k = h.dataset.k; set("sort", sk !== k ? `${k}.${k === "pc" || k === "room" ? "asc" : "desc"}` : sd === "asc" ? "" : `${k}.asc`); };
      h.onclick = go; h.onkeydown = (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), go());
    });
    const shownPc = f.byName[pc] ? pc : rows[0]?.name || "";
    detail(f, f.byName[shownPc]);
  }

  // "What links them?": with three or more troubled PCs on screen, one sentence about what they share
  async function links(rows) {
    const el = document.getElementById("links");
    const bad = rows.filter((m) => m.state === "warn" || m.state === "crit").map((m) => m.name);
    if (bad.length < 3) { el.hidden = true; linkKey = ""; return; }
    const key = bad.join(",");
    if (key === linkKey) return;
    linkKey = key;
    const r = await api(`/api/links?pcs=${encodeURIComponent(key)}`);
    if (!r.ok || linkKey !== key) return;
    el.innerHTML = `<b>${t("lkTitle")}</b> ${linkText(r.data.links)} <span class="mini">${t("lkFrom", { n: bad.length })}</span>`;
    el.hidden = false;
  }

  // the 24 h trend of each visible row: asked for together, kept for 5 minutes
  async function loadTrends(rows) {
    const now = Date.now();
    const need = rows.slice(0, 200).filter((m) => m.paired && !m.outside_plan && (!trends.has(m.name) || now - trends.get(m.name).at > 300000)).map((m) => m.name);
    if (!need.length || loadTrends.busy) return;
    loadTrends.busy = true;
    need.forEach((n) => trends.set(n, { at: now, data: trends.get(n)?.data }));
    const r = await api(`/api/trends?pcs=${encodeURIComponent(need.join(","))}`);
    loadTrends.busy = false;
    if (!r.ok) return;
    for (const [n, d] of Object.entries(r.data.trends)) trends.set(n, { at: now, data: d });
    document.querySelectorAll("[data-spark]").forEach((el) => { const d = trends.get(el.dataset.spark)?.data; if (d) el.innerHTML = spark(d, el.dataset.k); });
  }

  // a bulk action on the ticked rows: a dashboard of them, their CSV, their names
  function selBar(f) {
    const el = document.getElementById("selBar");
    const names = [...picked].filter((n) => f.byName[n]);
    if (!names.length) { el.hidden = true; el.innerHTML = ""; return; }
    const ro = !!store.status?.acting;
    el.hidden = false;
    el.innerHTML = `<b>${t("fcSelN", { n: names.length })}</b>
      ${ro ? "" : `<button class="btn sm primary" id="selDash" type="button">${t("fcSelDash")}</button>`}
      <button class="btn sm" id="selCsv" type="button">${t("fcSelCsv")}</button>
      <button class="btn sm" id="selCopy" type="button">${t("fcSelCopy")}</button>
      <button class="btn sm ghost" id="selClear" type="button">${t("fcSelClear")}</button><span class="mini" id="selMsg" role="status"></span>`;
    const msg = (s) => (el.querySelector("#selMsg").textContent = s);
    el.querySelector("#selClear").onclick = () => { picked.clear(); update(f); };
    el.querySelector("#selCsv").onclick = () => { const c = csvOf(names.map((n) => f.byName[n])); download(c.name, c.text); msg(t("fcSelCsvDone", { n: c.rows })); };
    el.querySelector("#selCopy").onclick = async () => msg((await copyText(names.join(", "))) ? t("copied") : "");
    el.querySelector("#selDash")?.addEventListener("click", async () => {
      const r = await api("/api/dashboards/save", { name: t("fcSelDashName", { n: names.length }).slice(0, 60), place: "dashboards",
        select: { names }, widgets: ["honeycomb", "status", "table", "problems"] });
      if (!r.ok) { msg(t("fcSelDashErr")); return; }
      loadDashboards();
      location.hash = `#/dashboards?d=${encodeURIComponent(r.data.dashboard.id)}`;
    });
  }
  return () => { unsub(); offD(); document.removeEventListener("click", closeCols); };
}

// which reading the row's trend shows: the one its first problem is about, the load otherwise
function trendKey(m, issues) {
  const c = issues?.[0]?.code || "";
  return /temp|over_normal|fan/.test(c) ? "temp" : /ram/.test(c) ? "ram" : "cpu";
}

function spark(d, key) {
  const v = d?.[key];
  if (!v || v.filter((x) => x != null).length < 2) return `<span class="mini">${t("fcTrendNone")}</span>`;
  const W = 72, H = 18, xs = v.map((x, i) => [i, x]).filter(([, x]) => x != null);
  const lo = Math.min(...xs.map(([, x]) => x)), hi = Math.max(...xs.map(([, x]) => x)), span = Math.max(5, hi - lo);
  const pts = xs.map(([i, x]) => `${((i / (v.length - 1)) * W).toFixed(1)},${(H - 2 - ((x - lo) / span) * (H - 4)).toFixed(1)}`).join(" ");
  const last = xs[xs.length - 1][1], unit = key === "temp" ? " °C" : "%";
  return `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${t("fcTrendAria", { what: t(key === "temp" ? "pCpuT" : key === "ram" ? "pRam" : "pCpu"), lo, hi, last: last + unit })}"><polyline fill="none" stroke="${key === "temp" ? "#f87171" : key === "ram" ? "#fbbf24" : "#60a5fa"}" stroke-width="1.6" points="${pts}"/></svg>`;
}

function whyText(m, issues) {
  if (!m.paired) return t("availNotSub");
  if (m.outside_plan) return outPlanText();
  if (m.unreachable) return t("unreachWhy", { dev: m.unreachable });
  if (!m.online) return t("offSince", { at: when(Date.now() / 1000 - m.last_seen_s) }) + ". " + t("offWhy");
  return issues.length ? issues.map((i) => reasonText(i, m)).join(" ") : t("noIssues");
}

const plain = (html) => html.replace(/<[^>]+>/g, "");
function haystack(m) {
  return [m.name, m.model, roomName(m.room), (m.tags || []).join(" "), plain(whyText(m, m.issues)), stateLabel(m.state, m),
    m.disk_kind, `${m.ram_gb} GB`, t("agent_" + m.agent)].join(" ").toLowerCase();
}

// Every row on screen, every field, in the order shown. The language of the page decides the separator.
export function csvOf(rows) {
  const header = [t("pc"), t("room"), t("seat"), t("model"), t("state"), t("pCpu") + " %", t("pRam") + " %", t("pCpuT") + " °C", t("norm") + " °C",
    t("pGpu") + " %", t("pDisk") + " %", t("pUp") + " h", t("pScore"), "RAM GB", t("csvDisk"), t("agTitle"), t("why"), t("since")];
  const iso = (ts) => (ts ? new Date(ts * 1000).toISOString().replace("T", " ").slice(0, 16) + " UTC" : "");
  const data = rows.map((m) => {
    const on = m.paired && m.online;
    return [m.name, roomName(m.room), m.seat, m.model, stateLabel(m.state, m), on ? m.cpu : null, on ? m.ram : null, on ? m.cpu_temp : null, on ? m.cpu_temp_normal : null,
      on ? m.gpu : null, on ? m.disk : null, on ? m.uptime_h : null, on ? m.score : null, m.ram_gb, m.disk_kind, t("agent_" + m.agent), plain(whyText(m, m.issues)), iso(m.issues[0]?.since_at)];
  });
  return { name: `central_fleet_${stamp()}.csv`, text: toCsv(header, data, lang()), rows: data.length };
}

function since(issue, f) {
  if (issue.since_at) return `<span title="${when(issue.since_at)}">${dur(f.generated_at - issue.since_at)}</span>`;
  if (!issue.since_tick) return t("sinceStart");
  const s = Math.max(0, (f.tick - issue.since_tick) * 2);
  return s < 120 ? t("agoS", { n: s }) : t("agoM", { n: Math.round(s / 60) });
}

function detail(f, m) {
  const el = document.getElementById("detail");
  if (!m) { el.innerHTML = ""; return; }
  const kpi = (l, v, cls = "") => `<div class="kpi ${cls}"><small>${l}</small><b class="num">${v}</b></div>`;
  const d = Math.floor(m.uptime_h / 24), h = m.uptime_h % 24;
  const st = m.problem_status || [];
  const notes = [
    m.learning_day ? `<div class="learn"><div><b>${t("learning")}</b><span>${t("dayOf", { d: m.learning_day })}</span></div><div class="lbar"><i style="width:${(m.learning_day / 7) * 100}%"></i></div><p>${t("learnWhy")}</p></div>` : "",
    m.agent === "stale" ? `<div class="dnote warn">${t("staleWhy", { s: m.last_seen_s })}</div>` : "",
    m.maint ? `<div class="dnote">${t("maintWhy")} <a href="#/rooms?room=${m.room}">${t("rmOpenRoom")} →</a></div>` : "",
    st.length ? `<div class="dnote">${t("prStatusOf", { list: [...new Set(st)].map((s) => t("prTab_" + s)).join(", ") })} <a href="#/problems?status=all&pc=${m.name}">${t("problems")} →</a></div>` : "",
  ].join("");
  const ranges = m.paired ? `<div class="hist-h"><span>${t("pcHistory")}</span><span class="right">${["24h", "7d", "30d"].map((r) => `<a class="chip" href="#/pc?name=${m.name}&range=${r}">${t("rng_" + r)}</a>`).join("")}</span></div>` : "";
  el.innerHTML = `<div class="card-h"><h2>${m.name}</h2><span class="pillst ${m.state}">${stateLabel(m.state, m)}</span><div class="right">${m.paired ? `<a class="chip on" href="#/pc?name=${m.name}">${t("fullView")} →</a>` : ""}<a class="chip" href="#/rooms?room=${m.room}&pc=${m.name}">${t("showOnMap")}</a><a class="chip" href="#/problems?status=all&pc=${m.name}">${t("problems")}</a></div></div>
    <div class="det">
      <div class="mini">${roomName(m.room)}, ${t("seat")} ${m.seat} · ${m.model} · ${m.cpu_model} · ${m.ram_gb} GB RAM · ${m.disk_kind} ${m.disk_gb} GB · ${t("invBoughtY", { y: m.year })} · ${t("readOnly")}${m.paired && m.online ? " · " + t("lastSeen", { s: m.last_seen_s }) : ""}</div>
      ${notes}
      ${m.outside_plan ? `<div class="todo"><b>${t("stOutPlan")}</b><p>${outPlanText()}</p><p><a href="#/account">${t("account")} →</a></p></div>` : m.unreachable ? `<div class="todo"><b>${t("unreachWhy", { dev: m.unreachable })}</b><p>${t("unreachTodo", { dev: m.unreachable })}</p><p><a href="#/problems">${t("problems")} →</a></p></div>${ranges}` : m.paired && !m.online ? `<div class="todo"><b>${t("offSince", { at: when(Date.now() / 1000 - m.last_seen_s) })}</b><p>${t("offWhy")}</p><p>${t("offTodo")}</p></div>${ranges}` : m.paired ? `<div class="det-k">
        ${kpi("CPU", m.cpu + "%", m.cpu > 80 ? "crit" : "")}${kpi("RAM", m.ram + "%", m.ram > 85 ? "warn" : "")}
        ${kpi(t("cpuTemp"), m.cpu_temp + " °C", m.cpu_temp - m.cpu_temp_normal > 12 ? "crit" : "")}${kpi(t("pDisk"), m.disk + "%", m.disk > 90 ? "warn" : "")}
        ${kpi(t("uptime"), (d ? d + " d " : "") + h + " h")}${kpi(t("pScore"), m.score, m.score < 50 ? "crit" : m.score < 75 ? "warn" : "")}</div>
      <div class="hist-h"><span>${t("historyTitle")}</span></div>${chart(m)}
      ${ranges}
      <div class="todo"><b>${t("whatToDo")}</b>${m.issues.length ? m.issues.map((i) => `<p>${todoText(i, m)}</p>`).join("") : `<p>${todoText(null, m)}</p>`}</div>` :
      `<div class="todo"><b>${t("whatToDo")}</b><p>${t("availNotSub")}.</p><p><a href="#/tests">${t("tests")} →</a></p></div>`}
    </div>`;
}

function chart(m) {
  const pts = store.history.map((p) => p.perPc[m.name]).filter(Boolean).slice(-60);
  if (pts.length < 2) return `<div class="chart empty-chart"><span>${t("chartCollecting")}</span></div>`;
  const W = 430, H = 130, x = (i) => (i / (pts.length - 1)) * W;
  const line = (j, max, col) => `<polyline fill="none" stroke="${col}" stroke-width="2" points="${pts.map((p, i) => `${x(i).toFixed(1)},${(H - (p[j] / max) * H).toFixed(1)}`).join(" ")}"/>`;
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">
    <line x1="0" y1="${H * 0.15}" x2="${W}" y2="${H * 0.15}" stroke="#ef4444" stroke-dasharray="4 5" opacity=".35"/>
    ${line(0, 100, "#60a5fa")}${line(1, 100, "#fbbf24")}${line(2, 100, "#f87171")}</svg>
    <div class="legend" style="margin-top:4px"><span><span class="ln" style="background:#60a5fa"></span>CPU %</span><span><span class="ln" style="background:#fbbf24"></span>RAM %</span><span><span class="ln" style="background:#f87171"></span>${t("cpuTemp")} °C</span></div>`;
}
