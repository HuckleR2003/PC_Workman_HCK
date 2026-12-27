// Main Dashboard: state numbers, the fleet honeycomb, what needs attention, averages.
import { help } from "../help.js";
import { linkText, num, reasonText, roomName, shortText, stateLabel, t, todoText } from "../i18n.js";
import { api, onFleet, startPolling, store } from "../store.js";
import { keyClick, setActions, shell, updateBadges } from "../shell.js";
import { dupHref, exportItems } from "../catalog.js";
import { openFocus } from "../focus.js";
import { mapData, mapHtml, siteLine } from "../map.js";
import { mountHighlighted } from "../review.js";
import { Honeycomb } from "../honeycomb.js";
import { dur, when } from "../when.js";
import { mountSections, SXI } from "../sections.js";
import { overviewSections } from "../sxdetails.js";
import { readyLine } from "../lessons.js";

let ui = { room: "all", sort: "seat" };

export function dashboardView() {
  const content = shell("overview", t("dashCrumb", { room: ui.room === "all" ? t("allRooms") : roomName(ui.room) }), t("dashTitle"));
  queueMicrotask(() => {
    document.getElementById("suLater")?.addEventListener("click", () => { sessionStorage.setItem("pcwc.setupLater", "1"); document.getElementById("suBanner")?.remove(); window.dispatchEvent(new Event("resize")); });
    document.querySelectorAll("#suBanner [data-fresh]").forEach((a) => a.addEventListener("click", () => sessionStorage.removeItem("pcwc.setup")));
  });
  content.innerHTML = `
  <div class="dash">
    ${store.config && !store.config.setup.done && sessionStorage.getItem("pcwc.setupLater") !== "1" ? `<div class="card su-banner" id="suBanner"><div><b>${t("suBanner")}</b><span>${t("suBannerSub")}</span></div>
      <a class="btn primary" href="#/setup?mode=quick&step=1&from=dashboard" data-fresh>${t("suQuick")}</a><a class="btn" href="#/setup?mode=steps&step=1&from=dashboard" data-fresh>${t("suSteps")}</a>
      <button class="btn ghost" id="suLater">${t("suLater")}</button></div>` : ""}
    <div id="fwCard"></div>
    <div class="dash-sx" id="dashSx">
      <div class="sx-plain" data-sx="kpis"><div class="ready-line" id="ready" aria-live="polite"></div><div class="kpis kpis6" id="kpis"></div><div class="dnotes" id="dnotes"></div></div>
      <div class="card honey-card" data-sx="honey">
        <div class="card-h"><h2>${t("honeyTitle")}</h2><span class="sub" id="hsub"></span>
          <div class="right" id="chips"></div></div>
        <div class="honey-box" id="honey"></div>
        <div class="honey-foot">
          <div class="legend"><span><span class="sw ok"></span>${t("stOk")}</span><span><span class="sw warn"></span>${t("stWarn")}</span><span><span class="sw crit"></span>${t("stCrit")}</span><span><span class="sw grey"></span>${t("stGrey")}</span><span><span class="sw v"></span>${t("addTile")}</span></div>
          <div class="legend"><span><span class="ln" style="background:var(--cpu)"></span>CPU</span><span><span class="ln" style="background:var(--gpu)"></span>GPU</span><span><span class="ln" style="background:var(--ram)"></span>RAM</span></div>
        </div>
      </div>
        <div class="card" data-sx="needs"><div class="card-h"><h2>${t("needsToday")}</h2><div class="right"><a class="chip" href="#/problems" id="seeAll"></a></div></div><div class="alist needs" id="alist"></div></div>
        <div class="sx-stack" data-sx="chg"><div class="card" id="chg"></div><div id="hlOv" class="hl-ov"></div></div>
        <div class="card map-card" id="mapCard" data-sx="map"><div class="card-h"><h2>${t("mapTitle")}</h2>
          <div class="right"><div class="sg sm" id="mapSeg">${["pl", "world"].map((v) => `<button data-v="${v}" class="${v === "pl" ? "on" : ""}" aria-pressed="${v === "pl"}">${t("mapV_" + v)}</button>`).join("")}</div>
          <button class="w-exp" id="mapBig" title="${t("fcOpen")}" aria-label="${t("fcOpen")}: ${t("mapTitle")}"><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button></div></div>
          <div id="mapBody" class="map-body"></div><div class="map-line" id="mapLine"></div><p class="map-credit">${t("mapCredit")} <a href="#/sites">${t("mapAll")} →</a></p></div>
        <div class="card grow" data-sx="avg"><div class="card-h"><h2>${t("avgTitle")}</h2><span class="sub" id="avgSub"></span></div><div class="avg" id="avg"></div></div>
    </div>
  </div>`;

  const hc = new Honeycomb(document.getElementById("honey"), {
    onClick: (tile) => { location.hash = tile.st === "plus" ? "#/tests" : `#/fleet?pc=${tile.name}&state=${tile.st}&from=dash`; },
    tooltip: tipHtml,
    // rooms side by side: "Sala 1 · 24 · 1 wymaga uwagi", a click on the name filters to that room
    groupHead: (room, ts) => {
      const pcs = ts.filter((x) => x.m), bad = pcs.filter((x) => x.st === "warn" || x.st === "crit").length;
      return `<button class="hg-btn" data-hroom="${room}" title="${roomName(room)} · ${pcs.length}${bad ? " · " + t("hgBad", { n: bad }) : ""}. ${t("hgOnly", { room: roomName(room) })}"><b>${roomName(room)}</b> · ${pcs.length}${bad ? ` · <span class="hg-bad">${t("hgBad", { n: bad })}</span>` : ""}</button>`;
    },
  });
  document.getElementById("honey").addEventListener("click", (e) => {
    const b = e.target.closest("[data-hroom]");
    if (b) { ui.room = b.dataset.hroom; dashboardView(); }
  });
  let ticks = 0, lastProblems = [];
  const unsub = onFleet((f) => { update(f); needs(); if (ticks % 5 === 0) changes(); if (ticks++ % 3 === 0) ready(); });

  // "Ready for lessons": one sentence per room, with the lesson times of that room
  async function ready() {
    const r = await api("/api/lessons");
    const el = document.getElementById("ready");
    if (r.ok && el) { const was = el.offsetHeight; el.innerHTML = readyLine(r.data.rooms); if (el.offsetHeight !== was) fitHoney(); }
  }
  startPolling();
  firstWeek();

  // "Needs you today": open problems nobody took yet, worst and oldest first, each with what to do
  async function needs() {
    const r = await api("/api/problems");
    const el = document.getElementById("alist");
    if (!r.ok || !el) return;
    const todo = r.data.problems.filter((p) => p.status === "todo");
    lastProblems = todo;
    document.getElementById("seeAll").textContent = t("seeAllPr", { n: todo.length });
    const lk = store.fleet?.links;
    el.innerHTML = (lk ? `<p class="links-line"><b>${t("lkTitle")}</b> ${linkText(lk)} <a href="#/fleet?sort=state">${t("lkLook")} →</a></p>` : "") + (todo.length ? todo.slice(0, 5).map((p) => {
      const m = store.fleet?.byName[p.pc] || { name: p.pc, uptime_h: 0 };
      return `<div class="aitem need" data-key="${p.key}" tabindex="0" role="link"><span class="bul" style="background:var(--${p.severity})"></span>
        <div><b>${p.pc}: ${shortText(p.issue, m)}</b><p>${todoText(p.issue, m)}</p><small>${roomName(p.room)} · ${t("prFor", { d: dur(r.data.now - p.since_at) })}</small></div>
        <button class="take" data-take="${p.key}" title="${t("prTakeHint")}">${t("prTakeShort")}</button></div>`;
    }).join("") : `<p class="empty">${t("nothingToday")}</p>`);
    el.querySelectorAll("[data-key]").forEach((a) => {
      a.onclick = () => (location.hash = `#/problems?key=${encodeURIComponent(a.dataset.key)}`);
      a.onkeydown = (e) => { if (e.key === "Enter") a.click(); };
    });
    el.querySelectorAll("[data-take]").forEach((b) => (b.onclick = async (e) => {
      e.stopPropagation();
      const x = await api("/api/problems/take", { keys: [b.dataset.take] });
      if (x.ok && store.fleet) { store.fleet.ops = { ...store.fleet.ops, ...x.data.counts }; updateBadges(); }
      needs();
    }));
  }

  // "Since your last visit": new, resolved, worse, better, switched off
  async function changes() {
    const r = await api("/api/changes");
    const el = document.getElementById("chg");
    if (!r.ok || !el) return;
    const c = r.data;
    const head = `<div class="card-h"><h2>${t("chgTitle", { at: when(c.since) })}</h2>${c.simulated ? `<span class="sub">${t("chgSim")}</span>` : ""}
      <div class="right">${c.first ? "" : `<button class="chip" id="seen">${t("chgSeen")}</button>`}</div></div>`;
    if (c.first) { el.innerHTML = head + `<p class="empty">${t("chgFirst")}</p>`; return; }
    const groups = [["new", "crit"], ["worse", "warn"], ["off", "grey"], ["resolved", "ok"], ["better", "ok"], ["on", "ok"]];
    const total = groups.reduce((n, [g]) => n + c[g].length, 0);
    const line = (g, x) => {
      const what = x.code ? t("pn_" + x.code) : "";
      const href = g === "new" ? `#/problems?key=${encodeURIComponent(x.key)}` : `#/fleet?pc=${x.pc}&from=dash`;
      return `<a class="cl" href="${href}"><span class="tag t-${g}">${t("chg_" + g)}</span><b>${x.pc}</b><span>${what || (x.was ? stateLabel(x.was) + " → " + stateLabel(x.state || "grey", store.fleet?.byName[x.pc]) : "")}</span></a>`;
    };
    el.innerHTML = head + `<div class="chg-n">${groups.map(([g, cls]) => `<span class="cn ${cls} ${c[g].length ? "" : "zero"}"><b class="num">${c[g].length}</b>${t("chg_" + g)}</span>`).join("")}</div>` +
      (total ? `<div class="chg-list">${groups.flatMap(([g]) => c[g].map((x) => line(g, x))).slice(0, 6).join("")}${total > 6 ? `<span class="mini">${t("chgMore", { n: total - 6 })}</span>` : ""}</div>` : `<p class="empty">${t("chgNone")}</p>`);
    const s = document.getElementById("seen");
    if (s) s.onclick = async () => { await api("/api/changes/seen", {}); changes(); };
  }

  function update(f) {
    updateBadges();
    const c = f.counts;
    // Short labels on the tiles (the full wording is the tooltip), so nothing is cut at 1280 px.
    const kpi = (cls, label, n, href, go, full) => `<a class="kpi ${cls}" href="${href}" title="${full || label}: ${go}"><small>${cls ? `<span class="sw ${cls}"></span>` : ""}<span class="kl">${label}</span></small><b class="num">${n}</b><span class="go">${go} →</span></a>`;
    document.getElementById("kpis").innerHTML =
      `<div class="kpi"><small>${t("allPcs")}</small><b class="num">${f.size}</b><span class="go">${f.size - c.grey} + ${c.grey}</span></div>` +
      kpi("ok", t("healthy"), c.ok, "#/fleet?state=ok&from=dash", t("kpiGo")) +
      kpi("warn", t("attention"), c.warn, "#/fleet?state=warn&from=dash", t("kpiGo")) +
      kpi("crit", t("critical"), c.crit, "#/fleet?state=crit&from=dash", t("kpiGo")) +
      kpi("grey", t("kOff"), f.off.length, "#/fleet?state=grey&from=dash", t("kpiGo")) +
      kpi("grey", t("kUnpaired"), f.waiting.length, "#/tests", t("tests"), t("notConfigured"));
    const notes = [];
    if (f.learning.length) notes.push(`<a class="dn" href="#/fleet?pc=${f.learning[0].name}&from=dash"><span class="sw v"></span>${t("dnLearning", { list: f.learning.map((m) => `${m.name} (${t("dayOf", { d: m.learning_day })})`).join(", ") })}</a>`);
    for (const d of f.ops?.down || []) { const n = f.machines.filter((m) => m.unreachable === d).length; notes.push(`<a class="dn hot" href="#/problems"><span class="sw crit"></span>${t("dnDown", { dev: d, n })}</a>`); }
    for (const r of f.ops?.maint_rooms || []) notes.push(`<a class="dn" href="#/rooms?room=${r}"><span class="sw warn"></span>${t("dnMaint", { room: roomName(r) })}</a>`);
    const stale = f.paired.filter((m) => m.agent === "stale");
    const offOnly = f.off.filter((m) => !m.unreachable);
    if (stale.length) notes.push(`<a class="dn" href="#/tests"><span class="sw grey"></span>${t("dnStale", { list: stale.map((m) => m.name).join(", ") })}</a>`);
    if (offOnly.length) notes.push(`<a class="dn" href="#/fleet?state=grey&from=dash"><span class="sw grey"></span>${t("dnOff", { list: offOnly.map((m) => m.name).join(", ") })}</a>`);
    const shelf = f.machines.filter((m) => m.unassigned);
    if (shelf.length) notes.push(`<a class="dn" href="#/rooms"><span class="sw v"></span>${t("dnShelf", { list: shelf.map((m) => m.name).join(", ") })}</a>`);
    const mu = store.fleet.usermsg_unread || 0;
    if (mu) notes.push(`<a class="dn hot" href="#/messages"><span class="sw warn"></span>${t("dnMsgs", { n: mu })}</a>`);
    document.getElementById("dnotes").innerHTML = notes.join("");

    // room chips and sort
    const rooms = [...new Set(f.machines.map((m) => m.room))];
    const cnt = (r) => f.machines.filter((m) => m.room === r).length;
    const chips = document.getElementById("chips");
    chips.innerHTML = `<span class="chip ${ui.room === "all" ? "on" : ""}" data-room="all">${t("allRooms")} · ${f.size}</span>` +
      rooms.map((r) => `<span class="chip ${ui.room === r ? "on" : ""}" data-room="${r}">${roomName(r)} · ${cnt(r)}</span>`).join("") +
      `<span class="chip" data-sort="1">${ui.sort === "seat" ? t("sortSeat") : t("sortState")} ▾</span>`;
    chips.querySelectorAll("[data-room]").forEach((el) => { el.onclick = () => { ui.room = el.dataset.room; dashboardView(); }; keyClick(el); el.setAttribute("aria-pressed", String(el.classList.contains("on"))); });
    chips.querySelector("[data-sort]").onclick = () => { ui.sort = ui.sort === "seat" ? "state" : "seat"; update(store.fleet); };
    keyClick(chips.querySelector("[data-sort]"));

    let ms = f.machines.filter((m) => ui.room === "all" || m.room === ui.room);
    if (ui.sort === "state") { const o = { crit: 0, warn: 1, ok: 2, grey: 3 }; ms = [...ms].sort((a, b) => o[a.state] - o[b.state] || a.id - b.id); }
    const tiles = ms.map((m) => ({ key: m.name, name: m.name, st: m.state, cpu: m.cpu, gpu: m.gpu, ram: m.ram, m,
      label: !m.paired ? t("waiting") : m.outside_plan ? t("stOutPlan") : m.unreachable ? t("unreachShort", { dev: m.unreachable }) : !m.online ? t("offShort") : m.maint ? t("rmMaint") : m.issues.length ? shortText(m.issues[0], m) : m.learning_day ? t("learnShort", { d: m.learning_day }) : t("stOk") }));
    // all rooms: each room its own comb, side by side, so the whole fleet fits the screen
    if (ui.room === "all" && rooms.length > 1) {
      const order = new Map(rooms.map((r, i) => [r, i]));
      tiles.sort((a, b) => order.get(a.m.room) - order.get(b.m.room));
      tiles.forEach((x) => (x.group = x.m.room));
    }
    tiles.push({ key: "+", st: "plus", label: t("addTile"), group: tiles.length ? tiles[tiles.length - 1].group : undefined });
    hc.render(tiles);
    const devHover = store.status?.dev_skip_login && new URLSearchParams(location.search).get("hover");
    if (devHover) { const i = tiles.findIndex((x) => x.name === devHover); const w = hc.nodes?.[i]?.wrap; if (w) { w.classList.add("dev-hover"); hc.showTip(w); } }
    fresh();
    if (!fitHoney.done) { fitHoney.done = true; requestAnimationFrame(fitHoney); }

    // averages and history
    const bar = (lbl, v, col) => `<div class="avg-row"><span>${lbl}</span><div><i style="width:${v}%;background:${col}"></i></div><b class="num">${v}%</b></div>`;
    const hottest = f.paired.reduce((a, m) => (m.cpu_temp > a.cpu_temp ? m : a), f.paired[0]);
    const restarts = f.issues.filter((x) => x.issue.code === "unexpected_restart").length;
    const hw = f.issues.filter((x) => ["whea_corrected", "smart_reallocated"].includes(x.issue.code)).length;
    document.getElementById("avgSub").textContent = `${f.paired.length} ${t("pcs")}`;
    document.getElementById("avg").innerHTML =
      bar(t("fleetCpu"), f.avg("cpu"), "var(--cpu)") + bar(t("fleetGpu"), f.avg("gpu"), "var(--gpu)") + bar(t("fleetRam"), f.avg("ram"), "var(--ram)") + bar(t("fleetDisk"), f.avg("disk"), "#a78bfa") +
      `<div class="mini-kpis">
        <div class="kpi"><small>${t("cool")}</small><b class="num">${f.median("cpu_temp")} °C</b></div>
        <a class="kpi ${hottest.state === "crit" ? "crit" : ""}" href="#/fleet?pc=${hottest.name}&from=dash"><small>${t("hot")} · ${hottest.name}</small><b class="num">${hottest.cpu_temp} °C</b></a>
        <div class="kpi"><small>${t("restarts")}</small><b class="num">${restarts}</b></div>
        <div class="kpi"><small>${t("events")}</small><b class="num">${hw}</b></div></div>
      <div class="hist-h"><span>${t("recent")}</span><span class="mini">${t("recentSub")}</span></div>
      <div class="hist">${history()}</div>`;
  }

  // Honest freshness: how old the data on screen is (counted every second, so a stopped refresh shows),
  // how many PCs report, and which are silent and since when.
  function fresh() {
    const f = store.fleet, el = document.getElementById("hsub");
    if (!f || !el) return;
    const counted = f.machines.filter((m) => m.paired && !m.outside_plan);
    const silent = counted.filter((m) => m.online === false || m.agent === "stale" || m.unreachable);
    const age = Math.max(0, Math.round((Date.now() - (store.receivedAt || Date.now())) / 1000));
    const nOut = f.machines.filter((m) => m.outside_plan).length, wait = f.machines.filter((m) => !m.paired).length;
    const since = (m) => when(Date.now() / 1000 - (m.last_seen_s || 0));
    el.innerHTML = `<span class="${age > 10 ? "fr-old" : ""}">${t("frAge", { s: age })}</span> · ${t("frReport", { r: counted.length - silent.length, n: counted.length })}` +
      (silent.length ? ` · <span class="fr-silent" title="${silent.map((m) => `${m.name}: ${t("frSince", { at: since(m) })}`).join(", ")}">${t("frSilent", { n: silent.length, list: silent.slice(0, 3).map((m) => `${m.name} (${t("frSince", { at: since(m) })})`).join(", ") + (silent.length > 3 ? " …" : "") })}</span>` : "") +
      (wait ? " · " + t("frWaiting", { n: wait }) : "") + (nOut ? " · " + t("honeyOut", { n: nOut }) : "");
  }
  const freshTimer = setInterval(fresh, 1000);

  // The whole fleet on one screen: the honeycomb card takes the room left under it on first sight, when that
  // is enough (420 px); otherwise it keeps the CSS height (the window minus the bars), so scrolling to it shows all.
  function fitHoney() {
    const c = document.querySelector('.dash-sx > [data-sx="honey"]'), sc = document.querySelector(".content");
    if (!c || !sc) return;
    if (c.classList.contains("sx-fixed") || c.classList.contains("sx-c") || innerWidth <= 1100) { c.style.height = ""; return; }
    const top = c.getBoundingClientRect().top - sc.getBoundingClientRect().top + sc.scrollTop;
    const room = Math.floor(sc.clientHeight - top - 14);
    const h = room >= 420 ? Math.min(room, 900) + "px" : "";
    if (c.style.height !== h) c.style.height = h;
  }
  const onFit = () => { clearTimeout(onFit.t); onFit.t = setTimeout(fitHoney, 120); };
  window.addEventListener("resize", onFit);

  const unHl = mountHighlighted(document.getElementById("hlOv"), { limit: 3 });

  // Locations: Poland or the world. A dot is a site: this Central live, the others examples.
  let mapView = "pl", mapSel = "waw";
  async function drawMap() {
    const geo = await mapData(), el = document.getElementById("mapBody");
    if (!el) return;
    if (!geo) { el.innerHTML = `<p class="empty">${t("mapNoData")}</p>`; return; }
    el.innerHTML = mapHtml(geo, mapView, mapSel);
    document.getElementById("mapLine").innerHTML = siteLine(mapSel);
    el.querySelectorAll("[data-city]").forEach((b) => (b.onclick = () => { mapSel = b.dataset.city; drawMap(); }));
  }
  document.querySelectorAll("#mapSeg [data-v]").forEach((b) => (b.onclick = () => {
    mapView = b.dataset.v;
    document.querySelectorAll("#mapSeg [data-v]").forEach((x) => { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", x === b); });
    drawMap();
  }));
  document.getElementById("mapBig").onclick = () => openFocus({
    title: t("mapTitle"), sub: t("mapBigSub"), wide: true,
    mount(body) {
      let v = mapView, sel = mapSel;
      const draw = async () => {
        const geo = await mapData();
        if (!geo || !body.isConnected) return;
        body.innerHTML = `<div class="sg" id="fmSeg">${["pl", "world"].map((x) => `<button data-v="${x}" class="${x === v ? "on" : ""}" aria-pressed="${x === v}">${t("mapV_" + x)}</button>`).join("")}</div>
          <div class="map-big">${mapHtml(geo, v, sel)}</div><div class="map-line">${siteLine(sel)}</div>
          <p class="map-credit">${t("mapCredit")} <a href="#/sites">${t("mapAll")} →</a></p>`;
        body.querySelectorAll("#fmSeg [data-v]").forEach((b) => (b.onclick = () => { v = b.dataset.v; draw(); }));
        body.querySelectorAll("[data-city]").forEach((b) => (b.onclick = () => { sel = b.dataset.city; draw(); }));
      };
      draw();
      return null;
    },
  });
  drawMap();
  const offMap = onFleet(() => { if (document.getElementById("mapLine")) document.getElementById("mapLine").innerHTML = siteLine(mapSel); });

  const sx = mountSections(document.getElementById("dashSx"), "overview", overviewSections({
    map: () => document.getElementById("mapBig").click(), problems: () => lastProblems,
  }), { pageTitle: t("overview"), duplicate: () => (location.hash = dupHref("page", "overview")) });
  setActions(`<span class="ro-chip">${t("roBuiltin")}</span><span class="mini">${t("acPageHint")}</span>`, [
    { id: "acMove", label: `${SXI.grip} ${t("sxMovePage")}`, run: () => sx.start(), title: t("sxMoveTitle") },
    { id: "acDup", label: t("acDuplicate"), kind: "primary", href: dupHref("page", "overview"), title: t("acPageDupHint") },
    { id: "acExp", label: t("acExport"), run: () => exportItems([], [{ kind: "page", id: "overview" }], "overview") },
  ]);
  return () => { unsub(); hc.destroy(); unHl(); offMap(); sx.destroy(); clearInterval(freshTimer); window.removeEventListener("resize", onFit); clearTimeout(onFit.t); };
}

function history() {
  const h = store.history.slice(-40);
  return h.map((p) => {
    const tot = p.size || 1, px = (n) => (n / tot) * 100 + "%";
    return `<div>${p.counts.crit ? `<i style="height:${px(p.counts.crit)};background:var(--crit)"></i>` : ""}${p.counts.warn ? `<i style="height:${px(p.counts.warn)};background:var(--warn)"></i>` : ""}<i style="height:${px(p.counts.ok)};background:var(--ok);opacity:.85"></i></div>`;
  }).join("");
}

export function tipHtml(tile) {
  if (tile.st === "plus") return "";
  const m = tile.m;
  if (!m.paired) return `<div class="t1"><span class="sw grey"></span>${m.name} · ${stateLabel("grey", m)}</div><div class="t2">${roomName(m.room)}, ${t("seat")} ${m.seat}</div><div class="hint">${t("availNotSub")}</div>`;
  if (m.outside_plan) return `<div class="t1"><span class="sw grey"></span>${m.name} · ${t("stOutPlan")}</div><div class="t2">${roomName(m.room)}, ${t("seat")} ${m.seat}</div><div class="warnline">${t("outPlanWhy")}</div>`;
  if (m.unreachable) return `<div class="t1"><span class="sw grey"></span>${m.name} · ${stateLabel("grey", m)}</div><div class="t2">${roomName(m.room)}, ${t("seat")} ${m.seat} · ${m.model}</div><div class="warnline crit">${t("unreachWhy", { dev: m.unreachable })}</div><div class="hint">${t("clickOpen", { pc: m.name })} →</div>`;
  if (!m.online) return `<div class="t1"><span class="sw grey"></span>${m.name} · ${stateLabel("grey", m)}</div><div class="t2">${roomName(m.room)}, ${t("seat")} ${m.seat} · ${m.model}</div><div class="kv"><span>${t("lastReport")}</span><b>${when(Date.now() / 1000 - m.last_seen_s)}</b></div><div class="hint">${t("offWhy")}</div>`;
  const r = (l, v, c) => `<div class="row"><span>${l}</span><div class="bar"><i style="width:${v}%;background:${c}"></i></div><b class="num">${v}%</b></div>`;
  const d = Math.floor(m.uptime_h / 24), h = m.uptime_h % 24;
  return `<div class="t1"><span class="sw ${m.state}"></span>${m.name} · ${stateLabel(m.state)}</div><div class="t2">${roomName(m.room)}, ${t("seat")} ${m.seat} · ${m.model}</div>
    ${r("CPU", m.cpu, "var(--cpu)")}${r("GPU", m.gpu, "var(--gpu)")}${r("RAM", m.ram, "var(--ram)")}
    <div class="kv"><span>${t("uptime")}</span><b class="num">${d ? d + " d " : ""}${h} h</b></div>
    <div class="kv" style="border:0;padding-top:0"><span>${t("cpuTemp")}</span><b class="num" ${m.cpu_temp - m.cpu_temp_normal > 12 ? 'style="color:#fca5a5"' : ""}>${m.cpu_temp} °C</b></div>
    ${m.issues.map((i) => `<div class="warnline ${i.state}">${reasonText(i, m)}</div>`).join("")}
    ${m.learning_day ? `<div class="kv"><span>${t("learning")} ${help("learn")}</span><b>${t("dayOf", { d: m.learning_day })}</b></div>` : ""}${m.maint ? `<div class="kv"><span>${t("rmMaint")}</span><b>✓</b></div>` : ""}
    <div class="hint">${t("clickOpen", { pc: m.name })} →</div>`;
}

// The first week: six steps, ticked by what Central sees (a paired PC, a delivered mail, a backup made).
async function firstWeek(d) {
  if (!d) { const r = await api("/api/first_week"); if (!r.ok) return; d = r.data; }
  const el = document.getElementById("fwCard");
  if (!el) return;
  if (!d.show) { el.innerHTML = ""; return; }
  el.innerHTML = `<section class="card fw-card" aria-labelledby="fwH"><div class="card-h"><h2 id="fwH">${t("fwTitle")}</h2>
      <span class="sub">${t("fwDone", { n: d.done, all: d.total })}</span><div class="right"><button class="btn sm ghost" id="fwHide">${t("fwHide")}</button></div></div>
    <ol class="fw-steps">${d.steps.map((s) => `<li class="${s.done ? "done" : ""}"><span class="fw-tick" aria-hidden="true">${s.done ? "✓" : ""}</span>
      <div><b>${t("fw_" + s.id)}</b><span class="mini">${t(s.done ? "fwSeen_" + s.id : "fwHow_" + s.id)}</span></div>
      ${s.done ? `<span class="pillst ok">${t("fwDoneOne")}</span>` : `<a class="btn sm" href="${s.href}">${t("fwGo")}</a>`}</li>`).join("")}</ol>
    <p class="mini fw-note">${t("fwNote")}</p></section>`;
  document.getElementById("fwHide").onclick = async () => { const r = await api("/api/first_week/hide", {}); if (r.ok) firstWeek(r.data); };
}
