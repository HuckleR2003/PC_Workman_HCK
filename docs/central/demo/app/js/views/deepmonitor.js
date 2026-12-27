// DeepMonitor: the whole fleet compared at once, then every PC's parameters.
import { diffText, num, reasonText, roomName, stateLabel, t } from "../i18n.js";
import { esc } from "../shell.js";
import { onFleet, startPolling, store } from "../store.js";
import { help } from "../help.js";
import { keyClick, setActions, shell, updateBadges } from "../shell.js";
import { dupHref, exportItems } from "../catalog.js";
import { mountSections, SXI } from "../sections.js";
import { deepSections } from "../sxdetails.js";

const CATS = [["overall", "#a78bfa"], ["cpu", "var(--cpu)"], ["gpu", "var(--gpu)"], ["ram", "var(--ram)"], ["disk", "#a78bfa"], ["temp", "#f87171"], ["net", "#67e8f9"]];
const MIN_MODEL = 5;  // fewer PCs of a model than this: no average, it would mislead
const DENSE_MAX = 48; // above this, ALL becomes a heat map without numbers
const fmtUp = (h) => (h >= 48 ? Math.round(h / 24) + " d" : h + " h");
const PARAMS = [
  ["pScore", (m) => m.score, (v) => (v < 50 ? "r" : v < 75 ? "w" : "g"), ""],
  ["pCpu", (m) => m.cpu, (v) => (v > 80 ? "r" : v > 60 ? "w" : ""), "%"],
  ["pCpuT", (m) => m.cpu_temp, (v, m) => (v - m.cpu_temp_normal > 12 ? "r" : v > 78 ? "w" : ""), "°"],
  ["pGpu", (m) => m.gpu, (v) => (v > 85 ? "r" : v > 70 ? "w" : ""), "%"],
  ["pGpuT", (m) => m.gpu_temp, (v) => (v > 85 ? "r" : v > 78 ? "w" : ""), "°"],
  ["pRam", (m) => m.ram, (v) => (v > 85 ? "w" : ""), "%"],
  ["pDisk", (m) => m.disk, (v) => (v > 90 ? "w" : ""), "%"],
  ["pUp", (m) => m.uptime_h, (v) => (v > 24 * 14 ? "w" : ""), "up"],
];
// Top / bottom N: metric, value, the limit lines drawn on the bar, and the scale
const TOPN = [
  ["cpu_temp", (m) => m.cpu_temp, (th, m) => ({ warn: m.cpu_temp_normal + Math.round(th.temp_over_norm * 0.6), crit: m.cpu_temp_normal + th.temp_over_norm }), 100, " °C"],
  ["disk", (m) => m.disk, (th) => ({ warn: th.disk_warn, crit: th.disk_crit }), 100, "%"],
  ["ram", (m) => m.ram, () => ({ warn: 85 }), 100, "%"],
  ["cpu", (m) => m.cpu, () => ({ warn: 80 }), 100, "%"],
  ["uptime", (m) => Math.round(m.uptime_h / 24), (th) => ({ warn: th.uptime_days }), 30, " d"],
  ["score", (m) => m.score, () => ({ warn: 60, low: true }), 100, ""],
];
const tn = { m: sessionStorage.getItem("pcwc.tnM") || "cpu_temp", d: sessionStorage.getItem("pcwc.tnD") || "top", n: +(sessionStorage.getItem("pcwc.tnN") || 5) };
let ui = { per: new URLSearchParams(location.search).get("per") === "all" ? 0 : 20, page: 0 };
// 0..1 intensity for the heat map
function norm(k, v) {
  const r = k === "pScore" ? (100 - v) / 60 : k === "pUp" ? v / 336 : k.endsWith("T") ? (v - 30) / 70 : v / 100;
  return Math.max(0, Math.min(1, r));
}

export function deepmonitorView() {
  const content = shell("deep", t("dmCrumb"), t("dmTitle"));
  setActions(`<span class="ro-chip">${t("roBuiltin")}</span><span class="mini">${t("acPageHint")}</span>`, [
    { id: "acMove", label: `${SXI.grip} ${t("sxMovePage")}`, run: () => sx.start(), title: t("sxMoveTitle") },
    { id: "acDup", label: t("acDuplicate"), kind: "primary", href: dupHref("page", "deepmonitor"), title: t("acPageDupHint") },
    { id: "acExp", label: t("acExport"), run: () => exportItems([], [{ kind: "page", id: "deepmonitor" }], "deepmonitor") },
  ]);

  content.innerHTML = `
  <div class="deep">
    <div class="deep-sx" id="deepSx">
      <div class="card" data-sx="compare"><div class="card-h"><h2>${t("dmCompare")}</h2>
        <div class="right"><div class="legend"><span><span class="sw ok"></span>${t("stOk")}</span><span><span class="sw warn"></span>${t("stWarn")}</span><span><span class="sw crit"></span>${t("stCrit")}</span><span><span class="sw grey"></span>${t("stGrey")}</span></div></div></div>
        <div class="card-note">${t("dmCompareSub")}</div><div class="segs" id="segs"></div></div>
      <div class="card diffs-card" data-sx="diffs"><div class="card-h"><h2>${t("diffs")}</h2></div><div class="dl" id="diffs"></div>
        <div class="card-h" style="padding-top:10px"><h2 style="font-size:13.5px">${t("errs")}</h2></div><div class="dl" id="errs"></div>
        <div class="cta"><a class="btn primary" href="#/fleet?from=dm">${t("goCenter")} →</a></div></div>
    <div class="card" data-sx="spread"><div class="card-h"><h2>${t("spread")}</h2><span class="sub">${t("spreadSub")}</span></div><div class="strips" id="strips"></div></div>
    <div class="card topn-card" data-sx="topn"><div class="card-h"><h2>${t("tnTitle")}</h2><span class="sub">${t("tnSub")}</span>
      <div class="right tn-tools"><select id="tnM" aria-label="${t("tnMetric")}">${TOPN.map(([k]) => `<option value="${k}">${t("tn_" + k)}</option>`).join("")}</select>
        <div class="sg sm" id="tnDir" role="group" aria-label="${t("tnDir")}"><button data-d="top">${t("tnTop")}</button><button data-d="bottom">${t("tnBottom")}</button></div>
        <div class="sg sm" id="tnN" role="group" aria-label="${t("tnCount")}">${[5, 10].map((n) => `<button data-n="${n}">${n}</button>`).join("")}</div></div></div>
      <div class="tn-list" id="tnList"></div><p class="mini pad" id="tnNote"></p></div>
      <div class="card" data-sx="models"><div class="card-h"><h2>${t("byModel")}</h2><span class="sub">${t("byModelSub", { n: MIN_MODEL })}</span></div><div class="models" id="models"></div></div>
      <div class="card" data-sx="upg"><div class="card-h"><h2>${t("upgTitle")}</h2><span class="sub">${t("upgSub")}</span></div><div class="upg" id="upg"></div></div>
    <div class="card grow" data-sx="params"><div class="card-h"><h2>${t("params")}</h2><span class="sub" id="range"></span>
      <div class="right"><span class="mini">${t("show")}</span><div class="pager" id="per"></div><div class="pager" id="pages"></div></div></div>
      <div class="mtx-wrap" id="mtx"></div></div>
    </div>
  </div>`;
  const sx = mountSections(document.getElementById("deepSx"), "deepmonitor", deepSections({}),
    { pageTitle: t("deepmonitor"), duplicate: () => (location.hash = dupHref("page", "deepmonitor")) });
  const unsub = onFleet(update);
  startPolling();
  const tnSel = document.getElementById("tnM");
  tnSel.value = tn.m;
  const tnMark = () => {
    document.querySelectorAll("#tnDir button").forEach((b) => b.classList.toggle("on", b.dataset.d === tn.d));
    document.querySelectorAll("#tnN button").forEach((b) => b.classList.toggle("on", +b.dataset.n === tn.n));
  };
  const tnSet = (k, v) => { tn[k] = v; sessionStorage.setItem("pcwc.tn" + k.toUpperCase(), v); tnMark(); if (store.fleet) drawTop(store.fleet); };
  tnSel.onchange = () => tnSet("m", tnSel.value);
  document.querySelectorAll("#tnDir button").forEach((b) => (b.onclick = () => tnSet("d", b.dataset.d)));
  document.querySelectorAll("#tnN button").forEach((b) => (b.onclick = () => tnSet("n", +b.dataset.n)));
  tnMark();

  function drawTop(f) {
    const [key, get, lim, max, unit] = TOPN.find((x) => x[0] === tn.m) || TOPN[0];
    const th = { temp_over_norm: 15, disk_warn: 90, disk_crit: 98, uptime_days: 14, ...(store.config?.values?.alerts || {}) };
    const low = key === "score";
    const rows = f.paired.map((m) => ({ m, v: get(m), l: lim(th, m) }))
      .sort((a, b) => (tn.d === "top") !== low ? b.v - a.v : a.v - b.v).slice(0, tn.n);
    const scale = Math.max(max, ...rows.map((r) => r.v));
    const pct = (v) => Math.max(0, Math.min(100, (v / scale) * 100));
    document.getElementById("tnList").innerHTML = rows.map(({ m, v, l }, i) => {
      const st = low ? (v < 50 ? "crit" : v < l.warn ? "warn" : "ok") : l.crit != null && v >= l.crit ? "crit" : v >= l.warn ? "warn" : "ok";
      return `<a class="tn-row" href="#/fleet?pc=${m.name}&from=dm"><span class="tn-i">${i + 1}</span><b>${m.name}</b><span class="mini">${esc(roomName(m.room))} · ${esc(m.model)}</span>
        <span class="tn-bar"><i class="st-${st}" style="width:${pct(v)}%"></i>${l.warn != null ? `<em class="tn-lim w" style="left:${pct(l.warn)}%" title="${t("tnWarnAt", { v: l.warn + unit })}"></em>` : ""}
          ${l.crit != null ? `<em class="tn-lim c" style="left:${pct(l.crit)}%" title="${t("tnCritAt", { v: l.crit + unit })}"></em>` : ""}</span>
        <span class="tn-v ${st}">${v}${unit}</span></a>`;
    }).join("") || `<p class="empty pad">${t("tnNone")}</p>`;
    document.getElementById("tnNote").innerHTML = key === "cpu_temp" ? `${t("tnNoteTemp")} ${help("norm")}` : key === "score" ? `${t("tnNoteScore")} ${help("score")}` : t("tnNoteLines");
  }

  function update(f) {
    updateBadges();
    drawTop(f);
    // colour bars: click a number -> Fleet Center filtered by that colour and category
    document.getElementById("segs").innerHTML = CATS.map(([c, col], i) => {
      const v = f.categories[c], tot = f.size;
      const parts = ["ok", "warn", "crit", "grey"].map((s) => v[s] ? `<a class="${s}" style="flex:${Math.max(v[s], tot * 0.04)}" href="#/fleet?state=${s === "grey" ? "grey" : s}&cat=${c}&from=dm" title="${v[s]}">${v[s]}</a>` : "").join("");
      return `<div class="seg-row"><span class="lbl"><span class="sw" style="background:${col}"></span>${t("cat_" + c)}</span><div class="seg ${i === 0 ? "big" : ""}">${parts}</div><span class="tot">${tot} ${t("pcs")}</span></div>`;
    }).join("");

    const li = (state, txt, href) => `<a class="dli" href="${href}"><span class="bul" style="background:var(--${state})"></span>${txt}</a>`;
    const diffs = f.issues.filter((x) => !["whea_corrected", "unexpected_restart"].includes(x.issue.code)).slice(0, 4);
    document.getElementById("diffs").innerHTML = diffs.map(({ issue, m }) => li(issue.state, diffText(issue, m, f), `#/fleet?pc=${m.name}&from=dm`)).join("") || `<p class="empty">${t("nothingNow")}</p>`;
    const errs = f.issues.filter((x) => ["whea_corrected", "unexpected_restart", "smart_reallocated"].includes(x.issue.code)).slice(0, 3);
    document.getElementById("errs").innerHTML = errs.map(({ issue, m }) => li(issue.state, `${m.name}: ${reasonText(issue, m)}`, `#/fleet?pc=${m.name}&from=dm`)).join("") || `<p class="empty">${t("noErrs")}</p>`;

    strips(f);
    models(f);
    upgrades(f);
    matrix(f);
  }
  return () => { unsub(); sx.destroy(); };
}

function strips(f) {
  const defs = [["pCpuT", "cpu_temp", 30, 100, "°C"], ["pCpu", "cpu", 0, 100, "%"], ["pRam", "ram", 0, 100, "%"], ["pDisk", "disk", 0, 100, "%"]];
  document.getElementById("strips").innerHTML = defs.map(([k, key, lo, hi, u]) => {
    const med = f.median(key), pos = (v) => (((Math.min(hi, Math.max(lo, v)) - lo) / (hi - lo)) * 100).toFixed(1);
    let dots = "", labels = "";
    f.paired.forEach((m) => {
      const v = m[key];
      const odd = (key === "cpu_temp" && v - m.cpu_temp_normal > 12) || (key === "cpu" && v > 80) || (key === "ram" && v > 85) || (key === "disk" && v > 90);
      const jitter = 8 + ((m.id * 37) % 24);
      dots += `<i class="${odd ? "odd" : ""}" style="left:${pos(v)}%;top:${jitter}px" title="${m.name}: ${v}${u}"></i>`;
      if (odd) labels += `<span style="left:${pos(v)}%">${m.name}</span>`;
    });
    return `<div class="strip"><div class="strip-h"><span>${t(k)}</span><span class="num">${t("median")} <b>${med}${u}</b></span></div>
      <div class="strip-t">${labels}${dots}<b style="left:${pos(med)}%"></b></div><div class="strip-f"><span>${lo}${u}</span><span>${hi}${u}</span></div></div>`;
  }).join("");
}

// Same model, same job: a model that runs hotter or breaks more often than the rest shows here
function models(f) {
  const by = {};
  f.paired.forEach((m) => (by[m.model] = by[m.model] || []).push(m));
  const avg = (ms, fn) => ms.reduce((s, m) => s + fn(m), 0) / ms.length;
  const delta = (m) => m.cpu_temp - m.cpu_temp_normal;
  const fleetDelta = avg(f.paired, delta), fleetShare = f.paired.filter((m) => m.issues.length).length / f.paired.length;
  const rows = Object.entries(by).sort((a, b) => b[1].length - a[1].length);
  document.getElementById("models").innerHTML = `<table class="tbl mtbl"><tr><th>${t("model")}</th><th>${t("pcs")}</th><th>${t("pScore")}</th><th>${t("mdTemp")}</th><th>${t("mdShare")}</th></tr>` +
    rows.map(([name, ms]) => {
      const href = `#/fleet?model=${encodeURIComponent(name)}&from=dm`;
      if (ms.length < MIN_MODEL) return `<tr data-href="${href}"><td><b>${esc(name)}</b></td><td class="num">${ms.length}</td><td colspan="3" class="mini">${t("mdFew")}</td></tr>`;
      const d = avg(ms, delta), share = ms.filter((m) => m.issues.length).length / ms.length;
      const hotCls = d - fleetDelta > 3 ? "crit" : "", shCls = share > fleetShare * 1.5 && share > 0.15 ? "warn" : "";
      return `<tr data-href="${href}"><td><b>${esc(name)}</b></td><td class="num">${ms.length}</td><td class="num">${Math.round(avg(ms, (m) => m.score))}</td>
        <td class="num"><span class="v ${hotCls}">${d >= 0 ? "+" : ""}${num(d, 1)} °C</span></td><td class="num"><span class="v ${shCls}">${Math.round(share * 100)}%</span></td></tr>`;
    }).join("") + "</table>" + `<p class="mini pad">${t("mdNote")}</p>`;
  document.querySelectorAll("#models [data-href]").forEach((tr) => { tr.onclick = () => (location.hash = tr.dataset.href); keyClick(tr, null); });
}

// What would make an old PC useful again, or what to plan money for
function upgrades(f) {
  const rows = f.machines.filter((m) => m.paired).map((m) => {
    const why = [];
    if (m.disk_kind === "HDD") why.push(t("upgHdd"));
    if (m.ram_gb <= 8) why.push(t("upgRam", { gb: m.ram_gb }));
    if (m.issues.some((i) => i.code === "smart_reallocated")) why.push(t("upgSmart"));
    return { m, why };
  }).filter((x) => x.why.length);
  document.getElementById("upg").innerHTML = rows.length ? rows.slice(0, 8).map(({ m, why }) =>
    `<a class="dli" href="#/fleet?pc=${m.name}&from=dm"><span class="bul" style="background:var(--${why.length > 1 ? "warn" : "v, #a78bfa"})"></span><b>${m.name}</b>&nbsp;${why.join(" · ")}</a>`).join("") +
    (rows.length > 8 ? `<p class="mini pad">${t("chgMore", { n: rows.length - 8 })}</p>` : "") + `<p class="mini pad">${t("upgNote")}</p>`
    : `<p class="empty">${t("upgNone")}</p>`;
}

function matrix(f) {
  const ms = f.machines;
  const all = ui.per === 0;
  const pages = all ? 1 : Math.ceil(ms.length / ui.per);
  ui.page = Math.min(ui.page, pages - 1);
  const show = all ? ms : ms.slice(ui.page * ui.per, ui.page * ui.per + ui.per);
  const heat = all && ms.length > DENSE_MAX;
  document.getElementById("range").textContent = all ? `${ms.length} / ${ms.length}` : `${ui.page * ui.per + 1}-${ui.page * ui.per + show.length} / ${ms.length}`;
  const per = document.getElementById("per");
  per.innerHTML = [10, 20, 0].map((n) => `<span class="chip ${ui.per === n ? "on" : ""}" data-per="${n}">${n || `${t("all")} · ${ms.length}`}</span>`).join("");
  per.querySelectorAll("[data-per]").forEach((el) => { el.onclick = () => { ui.per = +el.dataset.per; ui.page = 0; matrix(f); }; keyClick(el); });
  const pg = document.getElementById("pages");
  pg.innerHTML = all ? (heat ? `<span class="mini">${t("heatNote")}</span>` : "") :
    `<span class="mini">${t("page")}</span><span class="chip" data-p="-1">‹</span>` + Array.from({ length: pages }, (_, i) => `<span class="chip ${i === ui.page ? "on" : ""}" data-pg="${i}">${i + 1}</span>`).join("") + `<span class="chip" data-p="1">›</span>`;
  pg.querySelectorAll("[data-pg]").forEach((el) => { el.onclick = () => { ui.page = +el.dataset.pg; matrix(f); }; keyClick(el); });
  pg.querySelectorAll("[data-p]").forEach((el) => { el.onclick = () => { ui.page = Math.max(0, Math.min(pages - 1, ui.page + +el.dataset.p)); matrix(f); }; keyClick(el); el.setAttribute("aria-label", t(+el.dataset.p < 0 ? "pagePrev" : "pageNext")); });

  const stc = { ok: "var(--ok)", warn: "var(--warn)", crit: "var(--crit)", grey: "var(--grey)" };
  let h = `<table class="mtx ${all ? "dense" : ""} ${heat ? "heat" : ""}"><tr><th class="rh"></th>${show.map((m) =>
    `<th class="${m.state !== "ok" ? "hl" : ""}"><a href="#/fleet?pc=${m.name}&from=dm">${all ? m.name.slice(3) : m.name}</a><span class="pst" style="background:${stc[m.state]}"></span></th>`).join("")}</tr>`;
  PARAMS.forEach(([k, get, cls, u]) => {
    const missing = show.filter((m) => m.paired && m.online && !m.outside_plan && get(m) == null).length;    // no sensor: said, never drawn as 0
    h += `<tr><td class="rh">${t(k)}${missing ? `<small class="nosens-n">${t("noSensorN", { n: missing })}</small>` : ""}</td>${show.map((m) => {
      if (!m.paired || !m.online || m.outside_plan) return `<td class="c x" title="${m.name}: ${m.outside_plan ? t("stOutPlan") : stateLabel("grey", m)}">${heat ? "" : "·"}</td>`;
      if (get(m) == null) return `<td class="c nosens" title="${m.name} · ${t(k)}: ${t("noSensor")}">${heat || all ? "" : t("noSensorShort")}</td>`;
      const v = get(m), txt = u === "up" ? fmtUp(v) : all ? v : v + (u === "°" ? "°" : u);
      const c = cls(v, m);
      const tint = heat && !c ? ` style="background:rgba(167,139,250,${(0.06 + 0.5 * norm(k, v)).toFixed(2)})"` : "";
      return `<td class="c ${c} num"${tint} title="${m.name} · ${t(k)}: ${u === "up" ? fmtUp(v) : v + (u === "°" ? " °C" : u)}">${heat ? "" : txt}</td>`;
    }).join("")}</tr>`;
  });
  document.getElementById("mtx").innerHTML = h + "</table>";
}
