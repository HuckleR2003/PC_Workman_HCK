// Line charts with a legend and a crosshair, shared by every chart widget.
// Under each chart: one legend row per series with its lowest, average and highest value over the range.
// Hover (or touch) shows a vertical line and a tooltip with the time and every series at that point.
// The numbers travel with the chart as data-ck, so one listener serves every chart on the page.
import { t } from "./i18n.js";
import { store } from "./store.js";

const W = 400, H = 130;

// series: [{ label, col, vals: [number|null], dash: "" | "4 4" | "1 4", area: bool }]
// opts: { top, unit, digits, times: [ms|null], th: [warn, crit], ends: [left, right], band: [lo[], hi[]] | null, col }
export function lineChart(series, opts) {
  const n = Math.max(...series.map((s) => s.vals.length), 2);
  const all = series.flatMap((s) => s.vals).filter((v) => v != null);
  const top = opts.top ?? Math.max(10, ...all) * 1.1;
  const x = (i) => (i / Math.max(1, n - 1)) * W, y = (v) => H - (Math.min(Math.max(v, 0), top) / top) * H;
  const segs = (vals) => {
    const out = [];
    let cur = [];
    vals.forEach((v, i) => { if (v != null) cur.push([x(i), y(v)]); else if (cur.length) { out.push(cur); cur = []; } });
    if (cur.length) out.push(cur);
    return out;
  };
  const pts = (s) => s.map(([a, b]) => `${a.toFixed(1)},${b.toFixed(1)}`).join(" ");
  let band = "";
  if (opts.band) {
    const [lo, hi] = opts.band;
    band = segs(hi).map((s) => {
      const idx = s.map(([a]) => Math.round((a / W) * (n - 1)));
      return `<polygon points="${pts(s)} ${idx.reverse().map((i) => `${x(i).toFixed(1)},${y(lo[i] ?? hi[i]).toFixed(1)}`).join(" ")}" fill="${opts.col || series[0].col}" opacity=".10"/>`;
    }).join("");
  }
  const areas = series.filter((s) => s.area).map((s) => segs(s.vals).map((g) => `<polygon points="${g[0][0].toFixed(1)},${H} ${pts(g)} ${g[g.length - 1][0].toFixed(1)},${H}" fill="${s.col}" opacity=".13"/>`).join("")).join("");
  const lines = series.map((s) => segs(s.vals).map((g) => `<polyline points="${pts(g)}" fill="none" stroke="${s.col}" stroke-width="2" ${s.dash ? `stroke-dasharray="${s.dash}"` : ""} vector-effect="non-scaling-stroke"/>`).join("")).join("");
  const th = (opts.th || []).map((v, i) => (v == null ? "" : `<line x1="0" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="${i ? "var(--crit)" : "var(--warn)"}" stroke-dasharray="4 4" opacity=".7" vector-effect="non-scaling-stroke"/>`)).join("");
  const grid = [0.25, 0.5, 0.75].map((g) => `<line x1="0" x2="${W}" y1="${H * g}" y2="${H * g}" stroke="#2a2e44" stroke-dasharray="3 5" vector-effect="non-scaling-stroke"/>`).join("");
  const data = { n, unit: opts.unit || "", d: opts.digits ?? 0, times: opts.times || [], s: series.map((s) => ({ l: s.label, c: s.col, v: s.vals, w: s.who || null })) };
  return `<div class="lc lcx">
    <div class="lcx-plot" data-ck='${JSON.stringify(data).replace(/'/g, "&#39;")}'>
      <svg class="chart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">${grid}${band}${areas}${lines}${th}</svg>
      <i class="lcx-x" hidden></i><div class="lcx-tip" role="status" hidden></div>
    </div>
    <div class="lc-ax mini"><span>${opts.ends?.[0] ?? ""}</span><span>${fmtV(top, data)} ${t("ckTop")}</span><span>${opts.ends?.[1] ?? ""}</span></div>
    ${legend(series, data)}</div>`;
}

function fmtV(v, data) {
  if (v == null) return "·";
  const k = 10 ** data.d;
  return `${Math.round(v * k) / k}${data.unit}`;
}

// min / avg / max of each series over the range shown
function legend(series, data) {
  return `<ul class="lcx-leg">${series.map((s) => {
    const v = s.vals.filter((x) => x != null);
    const st = v.length ? [Math.min(...v), v.reduce((a, b) => a + b, 0) / v.length, Math.max(...v)] : null;
    const iMax = st ? s.vals.indexOf(st[2]) : -1, lastV = v.length ? v[v.length - 1] : null, at = st ? data.times[iMax] : null;
    const pc = s.who && iMax >= 0 ? s.who[iMax] : null;            // the highest value names its PC
    const atTxt = at ? new Date(at).toLocaleTimeString(document.documentElement.lang || "en", { hour: "2-digit", minute: "2-digit" }) : "";
    return `<li><i class="lcx-sw" style="--c:${s.col}" data-dash="${s.dash ? (s.dash === "1 4" ? "dot" : "dash") : ""}"></i><span class="lcx-l">${s.label}</span>
      ${st ? `<span class="lcx-st"><small>${t("ckLast")}</small> <b class="num">${fmtV(lastV, data)}</b> <small>${t("ckMin")}</small> <b class="num">${fmtV(st[0], data)}</b> <small>${t("ckAvg")}</small> <b class="num">${fmtV(st[1], data)}</b> <small>${t("ckMax")}</small> <b class="num" ${atTxt ? `title="${t("ckAt", { t: atTxt })}"` : ""}>${fmtV(st[2], data)}</b>${pc ? `<small class="lcx-pc">${pc}</small>` : ""}${atTxt ? `<small class="lcx-at">${atTxt}</small>` : ""}</span>` : `<span class="lcx-st mini">${t("ckNoData")}</span>`}</li>`;
  }).join("")}</ul>`;
}

function timeText(ms, span) {
  if (!ms) return "";
  const d = new Date(ms), lang = document.documentElement.lang || "en";
  if (span > 2 * 86400000) return d.toLocaleString(lang, { weekday: "short", day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" });
  if (span > 3 * 3600000) return d.toLocaleTimeString(lang, { hour: "2-digit", minute: "2-digit" });
  return d.toLocaleTimeString(lang, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

// The live history the page keeps (a few minutes, one point per tick): average, highest and lowest of the PCs,
// with the time of each point. j: the column in history rows (0 cpu, 1 ram, 2 cpu temperature, 3 gpu).
export function liveStats(names, j) {
  const h = store.history, ts = (store.tickSeconds || 2) * 1000;
  const lastTick = h.length ? h[h.length - 1].tick : 0, gen = (store.fleet?.generated_at || Date.now() / 1000) * 1000;
  const out = { avg: [], max: [], min: [], maxPc: [], minPc: [], times: [] };
  for (const pt of h) {
    const pv = names.map((n) => [pt.perPc[n]?.[j], n]).filter((x) => x[0] != null), v = pv.map((x) => x[0]);
    out.avg.push(v.length ? v.reduce((a, b) => a + b, 0) / v.length : null);
    out.max.push(v.length ? Math.max(...v) : null);
    out.min.push(v.length ? Math.min(...v) : null);
    out.maxPc.push(v.length ? pv.reduce((a, b) => (b[0] > a[0] ? b : a))[1] : null);      // which PC it was
    out.minPc.push(v.length ? pv.reduce((a, b) => (b[0] < a[0] ? b : a))[1] : null);
    out.times.push(gen - (lastTick - pt.tick) * ts);
  }
  return out;
}

// the three series every group chart shows: the group's average, its highest and its lowest PC.
// main: the one the widget is set to ("avg", "max" or "min") is drawn solid with an area, the others dashed and dotted.
export function groupSeries(stats, col, main = "avg") {
  const lighter = `color-mix(in srgb, ${col} 55%, #ffffff)`, dimmer = `color-mix(in srgb, ${col} 60%, #1a1d2e)`;
  return [
    { label: t("ckAvgPc"), col, vals: stats.avg, dash: main === "avg" ? "" : "4 4", area: main === "avg" },
    { label: t("ckHiPc"), col: main === "max" ? col : lighter, vals: stats.max, who: stats.maxPc, dash: main === "max" ? "" : "4 4", area: main === "max" },
    { label: t("ckLoPc"), col: main === "min" ? col : dimmer, vals: stats.min, who: stats.minPc, dash: main === "min" ? "" : "1 4", area: main === "min" },
  ];
}

// one listener for every chart on the page
let installed = false;
export function installCrosshair() {
  if (installed) return;
  installed = true;
  const hide = (plot) => { plot.querySelector(".lcx-x").hidden = true; plot.querySelector(".lcx-tip").hidden = true; };
  let last = null;
  document.addEventListener("pointermove", (e) => {
    const plot = e.target.closest?.(".lcx-plot");
    if (last && last !== plot) { hide(last); last = null; }
    if (!plot || plot.closest(".gl.editing")) return;
    let data;
    try { data = JSON.parse(plot.dataset.ck); } catch { return; }
    const r = plot.getBoundingClientRect(), f = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
    const i = Math.round(f * (data.n - 1)), px = (i / Math.max(1, data.n - 1)) * r.width;
    const line = plot.querySelector(".lcx-x"), tip = plot.querySelector(".lcx-tip");
    const ts = data.times.filter(Boolean), span = ts.length > 1 ? ts[ts.length - 1] - ts[0] : 0;
    const rows = data.s.map((s) => `<span><i style="background:${s.c}"></i>${s.l}${s.w?.[i] ? ` <small>${s.w[i]}</small>` : ""}<b class="num">${fmtV(s.v[i], data)}</b></span>`).join("");
    tip.innerHTML = `${data.times[i] ? `<time>${timeText(data.times[i], span)}</time>` : ""}${rows}`;
    line.hidden = false; tip.hidden = false;
    line.style.left = `${px}px`;
    const tw = tip.offsetWidth;
    tip.style.left = `${px + 12 + tw > r.width ? Math.max(0, px - 12 - tw) : px + 12}px`;
    last = plot;
  }, { passive: true });
  document.addEventListener("pointerleave", () => { if (last) { hide(last); last = null; } }, true);
}

installCrosshair();
