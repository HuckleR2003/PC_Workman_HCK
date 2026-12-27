// Full PC view: one PC over 1 h, 24 h, 7 days or 30 days. Readings per time bucket (average and
// highest), then lanes for problems, restarts and time switched off, then the list of what happened.
// The address holds PC, range and the lines shown, so a link or a saved view opens the same picture.
import { lang, num, roomName, stateLabel, t } from "../i18n.js";
import { api, onFleet, outPlanText, startPolling, store } from "../store.js";
import { esc, refreshTrail, shell, updateBadges, setActions } from "../shell.js";
import { replace, replaceQuiet } from "../nav.js";
import { dur, when } from "../when.js";
import { download, stamp, toCsv } from "../csv.js";
import { shareBar } from "../sharebar.js";
import { drawProcesses, drawThresholdCard } from "../thcard.js";
import { help } from "../help.js";
import { mountSections, SXI } from "../sections.js";
import { pcSections } from "../sxdetails.js";
import { simBadge } from "../simbadge.js";

const RANGES = ["1h", "24h", "7d", "30d"];
const METRICS = {
  cpu: { h: "pCpu", col: "#60a5fa", u: "%" },
  ram: { h: "pRam", col: "#fbbf24", u: "%" },
  temp: { h: "pCpuT", col: "#f87171", u: " °C" },
  gpu: { h: "pGpu", col: "#34d399", u: "%" },
  disk: { h: "pDisk", col: "#c084fc", u: "%" },
};
const STATE_COL = { crit: "#ef4444", warn: "#f5b400", ok: "#22c55e" };

export function pcView(params) {
  const P = new URLSearchParams(params);
  if (!P.get("name")) {                              // no PC named: the worst one, so the page is never empty
    const f = store.fleet;
    const pick = f?.machines.find((m) => m.state === "crit") || f?.machines.find((m) => m.paired) || { name: "PC-01" };
    P.set("name", pick.name);
    replace("#/pc?" + P.toString());
    return;
  }
  const name = P.get("name");
  if (!RANGES.includes(P.get("range"))) P.set("range", "24h");
  const content = shell("fleet", t("fcCrumb"), `${t("fullView")}: ${esc(name)}`);
  if (store.fleet?.byName?.[name]?.outside_plan) {   // above the licence's plan: no new readings; what was collected stays
    content.innerHTML = `<div class="card ac-sec"><h2>${esc(name)} · ${t("stOutPlan")}</h2><p>${outPlanText()}</p>
      <p class="op-keep">${t("opKeep")}</p>
      <p><button class="btn sm" id="opCsv" type="button">${t("opCsv")}</button> <a class="btn sm" href="#/account">${t("account")} →</a></p><p class="mini" id="opMsg" role="status"></p></div>`;
    document.getElementById("opCsv").onclick = async () => {
      const r = await api(`/api/pc_history?pc=${encodeURIComponent(name)}&range=30d`);
      const msg = document.getElementById("opMsg");
      if (!r.ok) { msg.textContent = t("opCsvNone"); return; }
      const c = csvOfHistory(r.data);
      if (!r.data.buckets.some(Boolean)) { msg.textContent = t("opCsvNone"); return; }
      download(c.name, c.text);
      msg.textContent = t("opCsvDone", { n: r.data.buckets.filter(Boolean).length });
    };
    return;
  }
  const query = () => P.toString().replace(/\+/g, "%20");
  // Lines shown: from the address, or by default the three main ones plus whatever this PC's problems are about.
  const defaults = () => ["cpu", "ram", "temp", ...(data?.episodes.some((e) => e.code === "disk_almost_full") ? ["disk"] : [])].join(".");
  const metrics = () => { const m = (P.get("m") || defaults()).split(".").filter((k) => METRICS[k]); return m.length ? m : ["cpu"]; };
  const set = (k, v) => { v ? P.set(k, v) : P.delete(k); replaceQuiet("#/pc?" + query()); refreshTrail(); bar.refresh(); };
  const twinsOn = () => P.get("tw") !== "0";

  content.innerHTML = `
  <div class="pcv">
    <div class="card pcv-head" id="head"></div>
    <div class="filters">
      <span class="mini">${t("pcRange")}</span>
      <span class="rseg" role="tablist" id="ranges">${RANGES.map((r) => `<button role="tab" data-r="${r}">${t("rng_" + r)}</button>`).join("")}</span>
      <span class="mini" style="margin-left:14px">${t("pcMetrics")}</span><span id="mets"></span>
    </div>
    <div id="share"></div>
    <div class="pcv-sx" id="pcSx">
    <div class="card pcv-chart" data-sx="chart">
      <div class="pcv-story" id="story" aria-live="polite"></div>
      <div class="pcv-sum" id="sum"></div>
      <div class="pcv-plot" id="plot"><div class="chart empty-chart"><span>${t("chartCollecting")}</span></div></div>
      <div class="pcv-tip" id="tip" hidden></div>
      <p class="mini pcv-note">${t("pcNote")}</p>
    </div>
      <div class="card" data-sx="th"><div class="card-h"><h2>${t("thTitle")} ${help("inherit")}</h2><span class="sub">${t("thSub")}</span></div><div id="thBox" class="th-box"></div></div>
      <div class="card" data-sx="rs"><div class="card-h"><h2>${t("rsTitle")}</h2><span class="sub">${t("rsSub")}</span>${simBadge("events", { compact: true })}</div><div id="rsBox" class="rs-box"></div></div>
      <div class="card pr-card" data-sx="pr"><div class="card-h"><h2>${t("procTitle")} ${help("procs")}</h2><span class="sub">${t("procSub")}</span><span class="ro-chip">${t("simulated")}</span></div><div id="prBox"></div></div>
    <div class="card" data-sx="events">
      <div class="card-h"><h2>${t("pcEvents")}</h2></div>
      <table class="tbl" id="events"></table>
    </div>
    </div>
  </div>`;

  let data = null, timer = null;
  const bar = shareBar(document.getElementById("share"), { route: "pc", query, csv: () => csvOfHistory(data) });
  const unsub = onFleet((f) => { updateBadges(); drawHead(f); });
  startPolling();

  function drawControls() {
    document.querySelectorAll("#ranges [data-r]").forEach((b) => {
      const on = b.dataset.r === P.get("range");
      b.classList.toggle("on", on); b.setAttribute("aria-selected", String(on));
      b.onclick = () => { if (!on) { set("range", b.dataset.r); load(); drawControls(); } };
    });
    const on = new Set(metrics());
    document.getElementById("mets").innerHTML = Object.entries(METRICS).map(([k, c]) =>
      `<span class="chip met ${on.has(k) ? "on" : ""}" data-m="${k}" role="button" tabindex="0" aria-pressed="${on.has(k)}"><i style="background:${c.col}"></i>${t(c.h)}</span>`).join("");
    const tw = data?.twins?.names?.length;
    if (tw) document.getElementById("mets").insertAdjacentHTML("beforeend", `<span class="chip met tw ${twinsOn() ? "on" : ""}" id="twChip" role="button" tabindex="0" aria-pressed="${twinsOn()}" title="${t("twTip", { n: tw })}"><i class="dash"></i>${t("twChip", { n: tw })}</span>`);
    const twc = document.getElementById("twChip");
    if (twc) { twc.onclick = () => { set("tw", twinsOn() ? "0" : ""); drawControls(); draw(); }; twc.onkeydown = (e) => e.key === "Enter" && twc.click(); }
    document.querySelectorAll("[data-m]").forEach((el) => {
      el.onclick = () => {
        const next = Object.keys(METRICS).filter((k) => (k === el.dataset.m ? !on.has(k) : on.has(k)));
        set("m", !next.length ? el.dataset.m : next.join(".") === defaults() ? "" : next.join("."));
        drawControls(); draw();
      };
      el.onkeydown = (e) => e.key === "Enter" && el.click();
    });
  }

  function drawHead(f) {
    const m = f?.byName[name];
    const el = document.getElementById("head");
    if (!m) { el.innerHTML = `<div class="card-h"><h2>${esc(name)}</h2></div><p>${t("pcUnknown")} <a href="#/fleet">${t("fleetCenter")} →</a></p>`; return; }
    el.innerHTML = `<div class="card-h"><h2>${m.name}</h2><span class="pillst ${m.state}">${stateLabel(m.state, m)}</span>
      <span class="mini">${roomName(m.room)}, ${t("seat")} ${m.seat} · ${m.model} · ${m.ram_gb} GB RAM · ${m.disk_kind} · ${t("agent_" + m.agent)}</span>
      ${m.disk_days ? `<span class="chip dk-fc ${m.disk_days <= 30 ? "st-warn on" : ""}" title="${t("pcDiskFcHow")}">${t("pcDiskFc", { n: m.disk_days, d: num(m.disk_per_day, 1) })}</span>` : ""}
      <div class="right"><a class="chip" href="#/fleet?pc=${m.name}">${t("fleetCenter")}</a><a class="chip" href="#/rooms?room=${m.room}&pc=${m.name}">${t("showOnMap")}</a><a class="chip" href="#/problems?status=all&pc=${m.name}">${t("problems")}</a></div></div>`;
  }

  async function load() {
    clearTimeout(timer);
    const r = await api(`/api/pc_history?pc=${encodeURIComponent(name)}&range=${P.get("range")}`);
    if (!document.getElementById("plot")) return;
    if (!r.ok) {
      data = null;
      document.getElementById("plot").innerHTML = `<div class="chart empty-chart"><span>${r.status === 404 ? t("pcUnknown") : t("prErr_net")}</span></div>`;
      return;
    }
    data = r.data;
    drawControls();
    draw();
    timer = setTimeout(load, P.get("range") === "1h" ? 15000 : 120000);
  }

  function draw() {
    if (!data) return;
    const plot = document.getElementById("plot");
    if (!plot) return;                                   // the page was left while a redraw was waiting
    if (data.never) {
      plot.innerHTML = `<div class="chart empty-chart"><span>${t("pcNever")} <a href="#/tests">${t("tests")} →</a></span></div>`;
      document.getElementById("sum").innerHTML = ""; document.getElementById("events").innerHTML = "";
      return;
    }
    const s = data.summary;
    document.getElementById("story").innerHTML = storyHtml(data);
    document.getElementById("sum").innerHTML = [
      `<span class="chip ${s.problems ? "st-warn on" : ""}"><b>${s.problems}</b> ${t("pcSumProblems")}</span>`,
      s.live ? `<span class="chip" title="${t("pcLiveWhy")}">+ <b>${s.live}</b> ${t("pcSumLive")}</span>` : "",
      `<span class="chip"><b>${s.restarts}</b> ${t("pcSumRestarts")}</span>`,
      data.availability ? `<span class="chip" title="${t("availHelp")}">${data.availability.too_little ? t("availTooLittle") : t("availChip", { p: num(data.availability.pct, 1), d: data.availability_days })}</span>` : "",
      s.absent_days ? `<span class="chip st-grey on" title="${t("pcAbsentHelp")}">${t("pcSumAbsent", { n: s.absent_days })}</span>` : "",
      s.off_hours ? `<span class="chip st-grey on">${t("pcSumOff", { d: dur(s.off_hours * 3600) })}</span>` : "",
      data.data_from && data.data_from > data.start ? `<span class="chip">${t("pcSince", { at: when(data.data_from) })}</span>` : "",
    ].join("");
    plot.innerHTML = svg(data, metrics(), plot.clientWidth || 900, twinsOn());
    hover(plot, data);
    events(data);
  }

  function events(d) {
    const rows = [];
    const live = {};
    for (const e of d.episodes) {
      if (e.live) { (live[e.code] ||= []).push(e); continue; }
      rows.push({ at: e.start, what: t("pn_" + e.code), lasted: e.end == null ? t("pcOngoing", { d: dur(d.now - e.start) }) : e.end > e.start ? dur(e.end - e.start) : "", st: e.state });
    }
    for (const r of d.restarts) rows.push({ at: r, what: t("pcRestart"), lasted: "", st: "" });
    if (d.off_at) rows.push({ at: d.off_at, what: t("stOff"), lasted: t("pcOngoing", { d: dur(d.now - d.off_at) }), st: "grey" });
    if (d.data_from && d.data_from > d.start) rows.push({ at: d.data_from, what: t("pcPaired"), lasted: "", st: "" });
    rows.sort((a, b) => b.at - a.at);
    const liveRows = Object.entries(live).map(([code, es]) => `<tr class="live"><td>${t("pcLiveHour")}</td><td>${t("pcLiveGroup", { what: t("pn_" + code), n: es.length })}</td><td>${t("pcLast", { at: when(es[0].start) })}</td><td><span class="pillst ${es[0].state}">${stateLabel(es[0].state)}</span></td></tr>`).join("");
    const MAX = 40;
    document.getElementById("events").innerHTML = `<tr><th>${t("pcWhen")}</th><th>${t("pcWhat")}</th><th>${t("pcLasted")}</th><th>${t("state")}</th></tr>` +
      liveRows + rows.slice(0, MAX).map((r) => `<tr><td class="num" title="${new Date(r.at * 1000).toLocaleString(lang())}">${when(r.at)}</td><td>${r.what}</td><td class="num">${r.lasted}</td><td>${r.st ? `<span class="pillst ${r.st}">${stateLabel(r.st, r.st === "grey" ? { paired: true } : undefined)}</span>` : ""}</td></tr>`).join("") +
      (rows.length > MAX ? `<tr><td colspan="4" class="mini">${t("chgMore", { n: rows.length - MAX })}</td></tr>` : "") +
      (!rows.length && !liveRows ? `<tr><td colspan="4" class="empty">${t("pcEventsNone")}</td></tr>` : "");
  }

  const onResize = () => { clearTimeout(onResize.t); onResize.t = setTimeout(draw, 150); };
  window.addEventListener("resize", onResize);
  drawControls();
  if (store.fleet) drawHead(store.fleet);
  load();
  drawThresholds();
  drawRestarts();
  drawProcesses(document.getElementById("prBox"), name);

  // Where each threshold of this PC comes from: the fleet, its room or this PC (closest wins).
  function drawThresholds() { drawThresholdCard(document.getElementById("thBox"), "pcs", name); }

  async function drawRestarts() {
    const r = await api(`/api/restarts?pc=${encodeURIComponent(name)}`), el = document.getElementById("rsBox");
    if (!el) return;
    if (!r.ok) { el.innerHTML = `<p class="pad mini">${t("rsNone")}</p>`; return; }
    const d = r.data;
    el.innerHTML = `<div class="rs-kinds">${Object.entries(d.count).map(([k, n]) => `<div class="rs-k ${k} ${n ? "" : "zero"}"><b>${n}</b><span>${t("rs_" + k)}</span></div>`).join("")}</div>
      <ul class="rs-list">${d.rows.slice(0, 8).map((x) => `<li class="${x.kind}"><span class="rs-dot"></span><b>${t("rs_" + x.kind)}</b><span class="mini">${when(x.at)}</span></li>`).join("")}</ul>
      <p class="mini pad">${d.count.unexpected + d.count.power_button ? t("rsHint") : t("rsCalm")}</p>`;
  }
  const sx = mountSections(document.getElementById("pcSx"), "pc", pcSections({ name, data: () => data }), { pageTitle: name });
  setActions(`<span class="mini">${t("sxMoveTitle")}</span>`, [
    { id: "acMove", label: `${SXI.grip} ${t("sxMovePage")}`, run: () => sx.start(), title: t("sxMoveTitle") },
  ]);
  return () => { unsub(); clearTimeout(timer); clearTimeout(onResize.t); window.removeEventListener("resize", onResize); sx.destroy(); };
}

// ---- the picture
const H = 230, LANES = 3, LANE = 16, PAD_L = 92, PAD_R = 10, TOP = 10;

// The PC's history in three sentences, from the same buckets, problems and restarts as the chart.
function storyHtml(d) {
  if (!d.story) return "";
  const line = (x) => {
    if (x.key === "normal") return t("st_normal", { range: t("rng_" + d.range).toLowerCase(), cpu: x.cpu, temp: x.temp, max: x.temp_max }) + (x.temp_normal ? " " + t("st_normalOwn", { n: x.temp_normal }) : "");
    if (x.key === "normal_none") return t("st_normalNone");
    const live = x.live ? " " + t("st_live", { n: x.live }) : "";
    if (x.key === "calm") return t(x.live ? "st_calmBefore" : "st_calm", { r: x.restarts }) + live;
    if (x.key === "events") return t("st_events", { p: x.problems, o: x.open, r: x.restarts, what: t("pn_" + x.longest), d: dur(x.longest_s) }) + (x.longest_open ? " " + t("st_stillOpen") : "") + live;
    if (x.key === "alone") return t("st_alone");
    if (x.key === "twins_none") return t("st_twinsNone", { n: x.n });
    const tp = x.temp === "same" ? t("st_tSame") : t(x.temp === "hot" ? "st_tHot" : "st_tCool", { n: Math.abs(x.temp_diff) });
    const cp = x.cpu === "same" ? t("st_cSame") : t(x.cpu === "high" ? "st_cHigh" : "st_cLow", { n: Math.abs(x.cpu_diff) });
    return t("st_twins", { n: x.n, model: esc(x.model), room: roomName(x.room), t: tp, c: cp });
  };
  return `<ol class="pcv-st">${d.story.map((x) => `<li>${line(x)}</li>`).join("")}</ol>`;
}

function svg(d, mets, width, twins = true) {
  const W = Math.max(480, width);
  const plotW = W - PAD_L - PAD_R;
  const span = d.now - d.start;
  const x = (ts) => PAD_L + Math.max(0, Math.min(1, (ts - d.start) / span)) * plotW;
  const y = (v) => TOP + H - (v / 100) * H;
  const total = TOP + H + 26 + LANES * (LANE + 6) + 4;
  const parts = [];
  // zones: no data before pairing, switched off, the live hour
  if (d.data_from && d.data_from > d.start) parts.push(zone(x(d.start), x(d.data_from), "nodata", t("pcNoData")));
  if (d.off_at) parts.push(zone(x(d.off_at), x(d.now), "off", t("stOff")));
  for (const [a, b] of d.absent || []) if (b > d.start) parts.push(zone(x(Math.max(a, d.start)), x(Math.min(b, d.now)), "off", t("pcAbsent")));
  if (d.range !== "1h" && !d.off_at) parts.push(zone(x(d.live_from), x(d.now), "live", t("pcLiveZone")));
  // grid
  for (const v of [0, 25, 50, 75, 100]) parts.push(`<line class="grid" x1="${PAD_L}" x2="${W - PAD_R}" y1="${y(v)}" y2="${y(v)}"/><text class="ax" x="${PAD_L - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`);
  for (const tk of ticks(d)) parts.push(`<line class="grid v" x1="${x(tk.t)}" x2="${x(tk.t)}" y1="${TOP}" y2="${TOP + H}"/><text class="ax" x="${x(tk.t)}" y="${TOP + H + 16}" text-anchor="middle">${tk.label}</text>`);
  // the PC's own normal for CPU temperature
  if (mets.includes("temp") && d.temp_normal) parts.push(`<line class="normal" x1="${PAD_L}" x2="${W - PAD_R}" y1="${y(d.temp_normal)}" y2="${y(d.temp_normal)}"/><text class="ax nm" x="${W - PAD_R - 4}" y="${y(d.temp_normal) - 5}" text-anchor="end">${t("pcNormal")} ${d.temp_normal} °C</text>`);
  // lines: average, with a faint band up to the highest value in each bucket
  const bx = (i) => x(d.start + (i + 0.5) * d.step);
  for (const k of mets) {
    const c = METRICS[k].col;
    for (const seg of segments(d.buckets)) {
      const avg = seg.map(([i, b]) => `${bx(i).toFixed(1)},${y(b[k][0]).toFixed(1)}`).join(" ");
      const top = seg.map(([i, b]) => `${bx(i).toFixed(1)},${y(b[k][1]).toFixed(1)}`).reverse().join(" ");
      if (seg.length > 1 && k !== "disk") parts.push(`<polygon points="${avg} ${top}" fill="${c}" opacity=".13"/>`);
      parts.push(seg.length > 1 ? `<polyline points="${avg}" fill="none" stroke="${c}" stroke-width="2" stroke-linejoin="round"/>` : `<circle cx="${bx(seg[0][0])}" cy="${y(seg[0][1][k][0])}" r="2.5" fill="${c}"/>`);
    }
  }
  // its twins: the median of the same model in the same room, dashed, for the same readings
  if (twins && d.twins?.buckets?.some(Boolean)) {
    for (const k of mets) {
      if (k === "disk") continue;
      const runs = [];
      let cur = [];
      d.twins.buckets.forEach((b, i) => { if (b) cur.push(`${bx(i).toFixed(1)},${y(b[k]).toFixed(1)}`); else if (cur.length) { runs.push(cur); cur = []; } });
      if (cur.length) runs.push(cur);
      for (const r of runs) if (r.length > 1) parts.push(`<polyline class="twin" points="${r.join(" ")}" fill="none" stroke="${METRICS[k].col}" stroke-width="1.5" stroke-dasharray="5 4" opacity=".75"/>`);
    }
  }
  // lanes
  const ly = (n) => TOP + H + 26 + n * (LANE + 6);
  const lanes = [t("pcLaneProblems"), t("pcLaneRestarts"), t("pcLaneOff")];
  lanes.forEach((l, n) => parts.push(`<rect class="lane" x="${PAD_L}" y="${ly(n)}" width="${plotW}" height="${LANE}" rx="4"/><text class="ax lane-l" x="${PAD_L - 8}" y="${ly(n) + 12}" text-anchor="end">${l}</text>`));
  for (const e of d.episodes) {
    const a = x(e.start), b = x(e.end ?? d.now);
    parts.push(`<rect class="ep" x="${a.toFixed(1)}" y="${ly(0) + 2}" width="${Math.max(3, b - a).toFixed(1)}" height="${LANE - 4}" rx="2" fill="${STATE_COL[e.state]}" opacity="${e.live ? 0.55 : 0.9}"><title>${esc(t("pn_" + e.code))} · ${when(e.start)}</title></rect>`);
  }
  for (const r of d.restarts) parts.push(`<path class="rst" d="M${x(r).toFixed(1)} ${ly(1) + 2} l5 6 l-5 6 l-5 -6 z"><title>${t("pcRestart")} · ${when(r)}</title></path>`);
  if (d.off_at) parts.push(`<rect x="${x(d.off_at)}" y="${ly(2) + 2}" width="${Math.max(3, x(d.now) - x(d.off_at))}" height="${LANE - 4}" rx="2" fill="#7c8098"/>`);
  parts.push(`<line id="cross" class="cross" x1="0" x2="0" y1="${TOP}" y2="${ly(2) + LANE}" visibility="hidden"/>`);
  return `<svg class="pcv-svg" width="${W}" height="${total}" viewBox="0 0 ${W} ${total}" role="img" aria-label="${t("fullView")}">${parts.join("")}</svg>
    <div class="legend">${mets.map((k) => `<span><span class="ln" style="background:${METRICS[k].col}"></span>${t(METRICS[k].h)}${METRICS[k].u === " °C" ? " °C" : " %"}</span>`).join("")}<span class="mini">${t("pcBand")}${twins && d.twins?.buckets?.some(Boolean) ? " · " + t("twLegend") : ""}</span></div>`;
}

function zone(a, b, cls, label) {
  return b - a < 1 ? "" : `<rect class="zone ${cls}" x="${a}" y="${TOP}" width="${b - a}" height="${H}"/>${b - a > 70 ? `<text class="ax zl" x="${(a + b) / 2}" y="${TOP + 14}" text-anchor="middle">${label}</text>` : ""}`;
}

function segments(buckets) {
  const out = []; let cur = [];
  buckets.forEach((b, i) => { if (b) cur.push([i, b]); else if (cur.length) { out.push(cur); cur = []; } });
  if (cur.length) out.push(cur);
  return out;
}

function ticks(d) {
  const step = { "1h": 600, "24h": 3 * 3600, "7d": 86400, "30d": 5 * 86400 }[d.range];
  const loc = lang() === "pl" ? "pl-PL" : "en-GB";
  const out = [];
  const first = new Date(d.start * 1000);
  if (step >= 86400) first.setHours(0, 0, 0, 0); else first.setMinutes(Math.ceil(first.getMinutes() / (step / 60)) * (step / 60), 0, 0);
  for (let ts = first.getTime() / 1000; ts <= d.now; ts += step) {
    if (ts < d.start) continue;
    const dt = new Date(ts * 1000);
    const label = d.range === "7d" ? dt.toLocaleDateString(loc, { weekday: "short", day: "numeric" })
      : d.range === "30d" ? dt.toLocaleDateString(loc, { day: "numeric", month: "short" })
      : dt.toLocaleTimeString(loc, { hour: "2-digit", minute: "2-digit" });
    out.push({ t: ts, label });
  }
  return out;
}

function hover(plot, d) {
  const svgEl = plot.querySelector("svg"), tip = document.getElementById("tip"), cross = plot.querySelector("#cross");
  if (!svgEl) return;
  const W = svgEl.viewBox.baseVal.width, plotW = W - PAD_L - PAD_R;
  svgEl.onmousemove = (ev) => {
    const r = svgEl.getBoundingClientRect();
    const px = ((ev.clientX - r.left) / r.width) * W;
    const i = Math.floor(((px - PAD_L) / plotW) * d.buckets.length);
    if (i < 0 || i >= d.buckets.length) { tip.hidden = true; cross.setAttribute("visibility", "hidden"); return; }
    const a = d.start + i * d.step, z = a + d.step, b = d.buckets[i];
    const eps = d.episodes.filter((e) => e.start < z && (e.end ?? d.now) >= a);
    const fmt = (ts) => new Date(ts * 1000).toLocaleString(lang() === "pl" ? "pl-PL" : "en-GB", { weekday: "short", hour: "2-digit", minute: "2-digit" });
    tip.innerHTML = `<b>${fmt(a)} - ${fmt(z)}</b>` +
      (b ? Object.entries(METRICS).map(([k, c]) => `<div><i style="background:${c.col}"></i>${t(c.h)} <span>${t("pcAvgMax", { a: b[k][0] + c.u, m: b[k][1] + c.u })}</span></div>`).join("")
        : `<div>${d.off_at && a >= d.off_at ? t("stOff") : t("pcNoData")}</div>`) +
      (eps.length ? `<div class="tip-eps">${eps.slice(0, 4).map((e) => `<span class="pillst ${e.state}">${t("pn_" + e.code)}</span>`).join(" ")}${eps.length > 4 ? " +" + (eps.length - 4) : ""}</div>` : "");
    tip.hidden = false;
    const cx = PAD_L + ((i + 0.5) / d.buckets.length) * plotW;
    cross.setAttribute("x1", cx); cross.setAttribute("x2", cx); cross.setAttribute("visibility", "visible");
    const left = (cx / W) * r.width + 14;
    tip.style.left = Math.min(left, r.width - 260) + "px";
    tip.style.top = "40px";
  };
  svgEl.onmouseleave = () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); };
}

// One row per time bucket: when, then average and highest of each reading.
export function csvOfHistory(d) {
  if (!d) return { name: "central_pc.csv", text: toCsv([t("pcWhen")], []), rows: 0 };
  const header = [t("pcWhen"), t("pcTo")];
  for (const k of Object.keys(METRICS)) header.push(`${t(METRICS[k].h)} ${t("pcAvg")}`, `${t(METRICS[k].h)} ${t("pcMax")}`);
  header.push(t("pcCsvNote"));
  const iso = (ts) => { const x = new Date(ts * 1000); x.setMinutes(x.getMinutes() - x.getTimezoneOffset()); return x.toISOString().replace("T", " ").slice(0, 16); };
  const rows = d.buckets.map((b, i) => {
    const a = d.start + i * d.step;
    const row = [iso(a), iso(a + d.step)];
    for (const k of Object.keys(METRICS)) row.push(b ? b[k][0] : null, b ? b[k][1] : null);
    row.push(b ? (a >= d.live_from ? t("pcLiveZone") : "") : d.off_at && a >= d.off_at ? t("stOff") : t("pcNoData"));
    return row;
  });
  return { name: `central_${d.pc}_${d.range}_${stamp()}.csv`, text: toCsv(header, rows, lang()), rows: rows.length };
}
