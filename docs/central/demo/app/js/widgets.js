// Widgets placed on the free grid. One function makes any widget from its item:
//   {id, type, x, y, w, h, title, locked, cfg: {metric, source, range, agg, warn, crit, color, refresh, empty, ...}}
// The older widget types (honeycomb, status, cpu...) are drawn by makeWidget in views/dashboards.js;
// here they get the same frame, a title of their own and a choice of PCs.
import { roomName, shortText, stateLabel, t } from "./i18n.js";
import { api, store } from "./store.js";
import { esc } from "./shell.js";
import { groupSeries, lineChart, liveStats } from "./chartkit.js";
import { HW_TYPES, makeHwItem } from "./hwwidgets.js";
import { groupOf, makeWidget } from "./views/dashboards.js";

// metric: unit, top of the scale, how to read it from a PC, index in the live history, lower is better?
export const METRIC = {
  cpu: { unit: "%", max: 100, get: (m) => m.cpu, hist: 0 },
  ram: { unit: "%", max: 100, get: (m) => m.ram, hist: 1 },
  gpu: { unit: "%", max: 100, get: (m) => m.gpu, hist: 3 },
  cpu_temp: { unit: " °C", max: 100, get: (m) => m.cpu_temp, hist: 2 },
  temp_over: { unit: " °C", max: 30, get: (m) => m.cpu_temp - m.cpu_temp_normal },
  disk: { unit: "%", max: 100, get: (m) => m.disk },
  disk_days: { unit: "", max: 120, get: (m) => m.disk_days, good: "high" },     // days until full; only disks that keep filling up
  uptime_h: { unit: " h", max: 24 * 30, get: (m) => m.uptime_h },
  score: { unit: "", max: 100, get: (m) => m.score, good: "high" },
  problems: { unit: "", max: 10, get: (m) => m.issues.length },
  fan: { unit: " rpm", max: 3000, get: (m) => m.fan_rpm ?? null },        // only PCs whose fan Windows can read
};
export const SWATCH = { violet: "#a78bfa", cyan: "#22d3ee", green: "#34d399", amber: "#f5b400", red: "#f87171", blue: "#60a5fa" };
const SERIES_IDX = { cpu: 0, ram: 1, cpu_temp: 2, gpu: 3 };

export const fmt = (metric, v) => {
  if (v == null || Number.isNaN(v)) return "·";
  if (metric === "uptime_h") return v >= 48 ? `${Math.floor(v / 24)} d` : `${Math.round(v)} h`;
  if (metric === "disk_days") return t("wDaysIn", { n: Math.round(v) });
  const d = METRIC[metric];
  return `${Math.round(v * 10) / 10}${d ? d.unit : ""}`;
};

// the colour a value gets: from the thresholds ("auto") or a fixed colour
export function colourOf(cfg, v) {
  if (cfg.color && cfg.color !== "auto") return SWATCH[cfg.color];
  const { warn, crit } = cfg, good = METRIC[cfg.metric]?.good === "high";
  if (v == null || (warn == null && crit == null)) return SWATCH.violet;
  const over = (x) => x != null && (good ? v <= x : v >= x);
  return over(crit) ? "var(--crit)" : over(warn) ? "var(--warn)" : "var(--ok)";
}

// The PCs a widget looks at: as the dashboard (its group, narrowed by the room and tag variables) or its own choice.
export function machinesFor(item, def, f, vars) {
  if (!f) return [];
  const src = item.cfg?.source || "dash";
  if (src === "dash") {
    let ms = groupOf(def, f);
    if (vars?.room) ms = ms.filter((m) => m.room === vars.room);
    if (vars?.tag) ms = ms.filter((m) => m.tags.includes(vars.tag));
    return ms;
  }
  const [k, v] = [src.slice(0, src.indexOf(":")), src.slice(src.indexOf(":") + 1)];
  return f.machines.filter((m) => (k === "room" ? m.room === v : k === "pc" ? m.name === v : m.tags.includes(v)));
}

const reporting = (ms) => ms.filter((m) => m.paired && m.online !== false && !m.outside_plan);
// the PCs that have a value for this metric (a steady disk has no "days until full")
const withValue = (ms, metric) => reporting(ms).filter((m) => (METRIC[metric] || METRIC.cpu).get(m) != null);

// Honest data: a grey line under every widget saying what it counts. "22 z 24 PC · 2 wyłączone · średnia ·
// próg z widżetu: uwaga 80 %". The count turns amber when PCs are missing, and its tooltip names them.
export function honestLine(ms, cfg = {}, kind = "metric") {
  const counted = ms.filter((m) => m.paired && !m.outside_plan);
  const off = counted.filter((m) => m.online === false);
  const d = METRIC[cfg.metric];
  const noVal = kind === "metric" && d ? counted.filter((m) => m.online !== false && d.get(m) == null) : [];
  const n = counted.length - off.length - noVal.length, notCounted = ms.length - counted.length;
  const parts = [`<span class="${n < counted.length ? "hn-miss" : ""}" title="${esc([...off.map((m) => `${m.name}: ${t("stOff")}`), ...noVal.map((m) => `${m.name}: ${t(cfg.metric === "disk_days" ? "hnSteady" : "noSensor")}`)].slice(0, 14).join(", "))}">${t("hnOf", { n, total: counted.length })}</span>`];
  if (off.length) parts.push(t("hnOff", { n: off.length }));
  if (noVal.length) parts.push(t(cfg.metric === "disk_days" ? "hnSteadyN" : "hnNoValue", { n: noVal.length }));
  if (notCounted) parts.push(t("hnNotCounted", { n: notCounted }));
  if (kind === "metric") {
    parts.push(t("agg_" + (cfg.agg || "avg")));
    if (cfg.color && cfg.color !== "auto") parts.push(t("hnFixedColour"));
    else if (cfg.warn != null || cfg.crit != null) parts.push(t("hnThWidget", { th: [cfg.warn != null ? t("hnWarn", { v: fmt(cfg.metric, cfg.warn) }) : "", cfg.crit != null ? t("hnCrit", { v: fmt(cfg.metric, cfg.crit) }) : ""].filter(Boolean).join(", ") }));
    else if (cfg.agg === "over") parts.push(t("hnThDefault", { v: fmt(cfg.metric, METRIC[cfg.metric]?.good === "high" ? 70 : 80) }));
    else parts.push(t("hnNoTh"));
  }
  return parts.join(" · ");
}
export function setHonest(el, html) {
  let f = el.querySelector(":scope > .w-honest");
  if (!f) { f = document.createElement("div"); f.className = "w-honest"; el.append(f); }
  if (f.innerHTML !== html) f.innerHTML = html;
}

// One number for a group: average, highest, lowest, or how many PCs are at or over "attention".
export function aggregate(ms, cfg) {
  const d = METRIC[cfg.metric] || METRIC.cpu, p = withValue(ms, cfg.metric);
  if (!p.length) return { v: null, who: null, n: 0 };
  const vals = p.map((m) => [d.get(m), m]);
  if (cfg.agg === "over") {
    const lim = cfg.warn ?? (d.good === "high" ? 70 : 80);
    return { v: vals.filter(([v]) => (d.good === "high" ? v <= lim : v >= lim)).length, who: null, n: p.length, count: true };
  }
  if (cfg.agg === "max" || cfg.agg === "min") {
    const pick = vals.reduce((a, b) => ((cfg.agg === "max" ? b[0] > a[0] : b[0] < a[0]) ? b : a));
    return { v: pick[0], who: pick[1], n: p.length };
  }
  return { v: vals.reduce((s, [v]) => s + v, 0) / vals.length, who: null, n: p.length };
}

// the live history kept by the page (the last few minutes), one point per tick
export function liveSeries(ms, metric, agg) {
  const j = SERIES_IDX[metric];
  if (j == null) return [];
  const names = reporting(ms).map((m) => m.name);
  return store.history.map((pt) => {
    const v = names.map((n) => pt.perPc[n]?.[j]).filter((x) => x != null);
    if (!v.length) return null;
    return agg === "max" ? Math.max(...v) : agg === "min" ? Math.min(...v) : v.reduce((a, b) => a + b, 0) / v.length;
  }).filter((x) => x != null);
}

// history over a range from the server, kept one minute per (metric, range, PCs)
const seriesCache = new Map();
export function rangeSeries(ms, metric, range, done) {
  const names = reporting(ms).map((m) => m.name).sort();
  const key = `${metric}|${range}|${names.join(",")}`, hit = seriesCache.get(key);
  if (hit && Date.now() - hit.at < 60000) return hit.data;
  if (!hit?.loading) {
    seriesCache.set(key, { ...(hit || {}), loading: true, at: hit?.at || 0 });
    api(`/api/series?metric=${metric}&range=${range}&pcs=${encodeURIComponent(names.join(","))}`).then((r) => {
      seriesCache.set(key, { at: Date.now(), data: r.ok ? r.data : null });
      done?.();
    });
  }
  return hit?.data || null;
}

let roomsCache = { at: 0, data: null, loading: false };
function rooms(done) {
  if (Date.now() - roomsCache.at > 30000 && !roomsCache.loading) {
    roomsCache.loading = true;
    api("/api/rooms").then((r) => { roomsCache = { at: Date.now(), data: r.ok ? r.data : roomsCache.data, loading: false }; done?.(); });
  }
  return roomsCache.data;
}

// "Highest CPU temperature · this dashboard"
export function autoTitle(item, def) {
  const c = item.cfg || {};
  if (["number", "gauge", "line", "bar"].includes(item.type) && c.metric) {
    const m = t("met_" + c.metric);
    return t("agt_" + (c.agg || "avg"), { m, M: m.charAt(0).toUpperCase() + m.slice(1) });
  }
  if (item.type === "topn" && c.metric) return t("wTopTitle", { n: c.n || 5, what: t("met_" + c.metric) });
  if (item.type === "map") return c.room ? roomName(c.room) : t("w_map");
  return t("w_" + item.type);
}
export function sourceText(item, vars) {
  const src = item.cfg?.source || "dash";
  if (src === "dash") return vars?.room ? roomName(vars.room) : vars?.tag ? t("tag_" + vars.tag) : t("srcDashW");
  const [k, v] = [src.slice(0, src.indexOf(":")), src.slice(src.indexOf(":") + 1)];
  return k === "room" ? roomName(v) : k === "tag" ? t("tag_" + v) : v;
}

function frame(item, def) {
  const el = document.createElement("section");
  el.className = `card w w-${item.type} gl-item`;
  el.dataset.id = item.id;
  el.dataset.w = item.type;
  el.innerHTML = `<div class="card-h"><h2>${esc(item.title || autoTitle(item, def))}</h2><span class="sub" data-sub></span><span class="w-tools"></span>
    <button class="w-exp" title="${t("fcOpen")}" aria-label="${t("fcOpen")}: ${esc(item.title || autoTitle(item, def))}"><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button></div><div class="wb"></div>`;
  return el;
}

const RANGE_LABEL = (r) => t("rng_" + r);
const empty = (cfg, key = cfg.metric === "disk_days" ? "wEmptyDiskDays" : "wEmptyNone") => `<p class="empty w-empty">${esc(cfg.empty || t(key))}</p>`;

// ---- the widget
export function makeItem(item, def, env) {
  const cfg = item.cfg || {};
  const vars = () => env.vars() || {};
  let el, body, sub, inner = null, timer = null, last = 0;
  const w = { item, update: () => {}, destroy: () => { inner?.destroy?.(); clearInterval(timer); } };
  const throttle = () => {
    const gap = cfg.refresh === "60s" ? 60000 : cfg.refresh === "10s" ? 10000 : 0;
    if (gap && Date.now() - last < gap && last) return true;
    last = Date.now();
    return false;
  };

  if (["honeycomb", "status", "quality", "trend", "cpu", "gpu", "ram", "temp", "table", "problems", "uptime"].includes(item.type)) {
    inner = makeWidget(item.type, 12, def);
    el = inner.el;
    el.classList.add("gl-item");
    el.dataset.id = item.id;
    el.style.gridColumn = "";
    const h2 = el.querySelector(".card-h h2");
    if (item.title) h2.textContent = item.title;
    el.querySelector(".card-h .sub")?.insertAdjacentHTML("afterend", '<span class="w-tools"></span>');
    w.update = (f, force) => {
      if (!force && throttle()) return;
      const ms = machinesFor(item, def, f, vars());
      if (!ms.length) { el.querySelector(".wb").innerHTML = empty(cfg); return; }
      inner.update(ms, f);
      setHonest(el, honestLine(ms, cfg, "count"));
    };
    w.el = el;
    return w;
  }

  el = frame(item, def);
  body = el.querySelector(".wb");
  sub = el.querySelector("[data-sub]");
  w.el = el;
  const redraw = () => w.update(store.fleet, true);

  if (HW_TYPES.has(item.type)) {
    const hw = makeHwItem(item, def, env, el, body, sub);
    hw.update = ((up) => (f, force) => { if (!force && throttle()) return; up(f); })(hw.update);
    return hw;
  }
  if (item.type === "number" || item.type === "gauge") {
    w.update = (f, force) => {
      if (!force && throttle()) return;
      const ms = machinesFor(item, def, f, vars()), a = aggregate(ms, cfg);
      sub.textContent = sourceText(item, vars());
      setHonest(el, honestLine(ms, cfg));
      if (a.v == null) { body.innerHTML = empty(cfg); return; }
      const col = colourOf(cfg, a.v), d = METRIC[cfg.metric] || METRIC.cpu;
      const val = a.count ? String(a.v) : fmt(cfg.metric, a.v);
      const note = a.count ? t("wOverN", { n: a.n, lim: fmt(cfg.metric, cfg.warn ?? 80) }) : a.who ? `<a href="#/pc?name=${a.who.name}">${a.who.name}</a>` : t("wOfN", { n: a.n });
      if (item.type === "number") {
        const sp = liveSeries(ms, cfg.metric, cfg.agg === "over" ? "avg" : cfg.agg);
        body.innerHTML = `<div class="nt"><b class="nt-v num" style="color:${col}">${val}</b><span class="nt-n mini">${note}</span>
          ${sp.length > 2 ? spark(sp, col, d.max) : ""}</div>`;
      } else {
        const top = a.count ? Math.max(a.n, 1) : d.max, p = Math.max(0, Math.min(1, a.v / top));
        body.innerHTML = `<div class="gg">${gauge(p, col, cfg, top)}<b class="gg-v num" style="color:${col}">${val}</b><span class="mini gg-n">${note}</span></div>`;
      }
    };
  } else if (item.type === "line") {
    w.update = (f, force) => {
      if (!force && throttle()) return;
      const ms = machinesFor(item, def, f, vars());
      let rng = cfg.range === "dash" || !cfg.range ? vars().range || "live" : cfg.range;
      if (rng === "live" && SERIES_IDX[cfg.metric] == null) rng = "1h";        // the disk has no live history: the last hour
      sub.textContent = `${sourceText(item, vars())} · ${RANGE_LABEL(rng)}`;
      setHonest(el, honestLine(ms, cfg));
      const d = METRIC[cfg.metric] || METRIC.cpu, col = cfg.color && cfg.color !== "auto" ? SWATCH[cfg.color] : SWATCH.violet;
      if (!reporting(ms).length) { body.innerHTML = empty(cfg); return; }
      const main = cfg.agg === "max" ? "max" : cfg.agg === "min" ? "min" : "avg";
      if (rng === "live") {
        const st = liveStats(reporting(ms).map((m) => m.name), SERIES_IDX[cfg.metric]);
        body.innerHTML = st.avg.filter((v) => v != null).length < 2 ? `<div class="chart empty-chart"><span>${t("chartCollecting")}</span></div>`
          : chart(st, col, d, cfg, [t("rngAgoLive"), t("now")], main);
        return;
      }
      const data = rangeSeries(ms, cfg.metric, rng, redraw);
      if (!data) { body.innerHTML = `<div class="chart empty-chart"><span>${t("wLoading")}</span></div>`; return; }
      const st = { avg: [], max: [], min: [], maxPc: [], minPc: [], times: [] };
      data.points.forEach((p, i) => {
        st.avg.push(p ? p.avg : null); st.max.push(p ? p.max : null); st.min.push(p ? p.min : null);
        st.maxPc.push(p?.max_pc ?? null); st.minPc.push(p?.min_pc ?? null); st.times.push((data.start + (i + 0.5) * data.step) * 1000);
      });
      if (!data.pcs && cfg.metric === "fan") { body.innerHTML = empty(cfg, "wEmptyFan"); return; }
      body.innerHTML = st.avg.filter((v) => v != null).length < 2 ? empty(cfg) : chart(st, col, d, cfg, [t("rngAgo_" + rng), t("now")], main);
    };
  } else if (item.type === "bar") {
    w.update = (f, force) => {
      if (!force && throttle()) return;
      const all = machinesFor(item, def, f, vars()), ms = withValue(all, cfg.metric), by = cfg.by || "room";
      sub.textContent = `${sourceText(item, vars())} · ${t("by_" + by)}`;
      setHonest(el, honestLine(all, cfg));
      if (!ms.length) { body.innerHTML = empty(cfg); return; }
      const groups = {};
      ms.forEach((m) => (groups[m[by]] ||= []).push(m));
      const rows = Object.entries(groups).map(([k, g]) => [k, aggregate(g, cfg)]).sort((a, b) => b[1].v - a[1].v);
      const d = METRIC[cfg.metric] || METRIC.cpu, top = Math.max(1, ...rows.map(([, a]) => (a.count ? a.n : Math.max(d.max, a.v))));
      const lbl = (k) => (by === "room" ? roomName(k) : by === "kind" ? t("kind_" + k) : k);
      body.innerHTML = `<div class="bars">${rows.map(([k, a]) => `<div class="bar-r"><span title="${esc(lbl(k))}">${esc(lbl(k))}</span>
        <div><i style="width:${(a.v / top) * 100}%;background:${colourOf(cfg, a.v)}"></i></div><b class="num">${a.count ? a.v : fmt(cfg.metric, a.v)}</b></div>`).join("")}</div>`;
    };
  } else if (item.type === "topn") {
    w.update = (f, force) => {
      if (!force && throttle()) return;
      const all = machinesFor(item, def, f, vars()), ms = withValue(all, cfg.metric), d = METRIC[cfg.metric] || METRIC.disk;
      sub.textContent = sourceText(item, vars());
      setHonest(el, honestLine(all, { ...cfg, agg: "list" }));
      if (!ms.length) { body.innerHTML = empty(cfg); return; }
      const rows = [...ms].sort((a, b) => (cfg.order === "asc" ? d.get(a) - d.get(b) : d.get(b) - d.get(a))).slice(0, cfg.n || 5);
      const top = Math.max(d.max, ...rows.map((m) => d.get(m)));
      body.innerHTML = `<div class="topn">${rows.map((m, i) => `<a class="tn-r" href="#/pc?name=${m.name}"><span class="tn-i">${i + 1}</span><b>${m.name}</b><small>${roomName(m.room)}</small>
        <div><i style="width:${Math.max(6, (d.get(m) / top) * 100)}%;background:${colourOf(cfg, d.get(m))}"></i></div><em class="num">${fmt(cfg.metric, d.get(m))}</em></a>`).join("")}</div>`;
    };
  } else if (item.type === "map") {
    w.update = (f, force) => {
      if (!force && throttle()) return;
      const rs = rooms(redraw);
      if (!rs || !f) { body.innerHTML = `<p class="empty">${t("wLoading")}</p>`; return; }
      const ms = groupOf(def, f), want = cfg.room && cfg.room !== "dash" ? cfg.room : vars().room || ms[0]?.room;
      const r = rs.rooms.find((x) => x.id === want) || rs.rooms[0];
      if (!r) { body.innerHTML = empty(cfg); return; }
      sub.textContent = item.title ? roomName(r.id) : "";
      el.querySelector(".card-h h2").textContent = item.title || roomName(r.id);
      const by = Object.fromEntries(f.machines.map((m) => [m.name, m]));
      const cells = [];
      for (const [pc, [c, rw]] of Object.entries(r.positions)) {
        const m = by[pc];
        if (m) cells.push(`<a class="mp-c ${m.state}" href="#/pc?name=${pc}" style="grid-column:${c + 1};grid-row:${rw + 1}" title="${pc} · ${stateLabel(m.state)}${m.issues[0] ? " · " + esc(shortText(m.issues[0], m)) : ""}">${pc.replace(/^PC-/, "")}</a>`);
      }
      body.innerHTML = `<div class="mp" style="grid-template-columns:repeat(${r.cols},1fr);grid-template-rows:repeat(${r.rows},1fr)">${cells.join("")}</div>`;
    };
  } else if (item.type === "text") {
    const html = esc(cfg.text || "").split("\n").map((l) => (l.startsWith("- ") ? `<li>${l.slice(2)}</li>` : l ? `<p>${l}</p>` : "")).join("")
      .replace(/(<li>.*?<\/li>)+/g, (x) => `<ul>${x}</ul>`).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");
    w.update = () => { body.innerHTML = cfg.text ? `<div class="tx tx-${cfg.size || "m"}">${html}</div>` : empty(cfg, "wTextEmpty"); };
    el.querySelector(".w-exp")?.remove();
  } else if (item.type === "clock") {
    const tick = () => {
      const d = new Date(), lang = document.documentElement.lang || "en";
      body.innerHTML = `<div class="ck"><b class="num">${d.toLocaleTimeString(lang, { hour: "2-digit", minute: "2-digit", ...(cfg.seconds ? { second: "2-digit" } : {}) })}</b>
        ${cfg.date !== false ? `<span>${d.toLocaleDateString(lang, { weekday: "long", day: "numeric", month: "long" })}</span>` : ""}</div>`;
    };
    w.update = () => tick();
    timer = setInterval(tick, 1000);
    el.querySelector(".w-exp")?.remove();
  }
  return w;
}

// ---- small drawings
function spark(s, col, max) {
  const W = 200, H = 40, hi = Math.max(max * 0.2, ...s), x = (i) => (i / (s.length - 1)) * W, y = (v) => H - (v / hi) * H;
  return `<svg class="nt-sp" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none"><polyline points="${s.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ")}" fill="none" stroke="${col}" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`;
}

function gauge(p, col, cfg, top) {
  const R = 52, C = Math.PI * R, mark = (v) => (v == null ? "" : (() => {
    const a = Math.PI * (1 - Math.max(0, Math.min(1, v / top)));
    return `<line x1="${60 + Math.cos(a) * 44}" y1="${62 - Math.sin(a) * 44}" x2="${60 + Math.cos(a) * 60}" y2="${62 - Math.sin(a) * 60}" stroke="${v === cfg.crit ? "var(--crit)" : "var(--warn)"}" stroke-width="2"/>`;
  })());
  return `<svg class="gg-s" viewBox="0 0 120 68"><path d="M8 62a52 52 0 0 1 104 0" fill="none" stroke="var(--panel2)" stroke-width="10" stroke-linecap="round"/>
    <path d="M8 62a52 52 0 0 1 104 0" fill="none" stroke="${col}" stroke-width="10" stroke-linecap="round" stroke-dasharray="${(p * C).toFixed(1)} ${C.toFixed(1)}"/>${cfg.agg === "over" ? "" : mark(cfg.warn) + mark(cfg.crit)}</svg>`;
}

// a group chart: the average, the highest and the lowest PC over time, with a legend (min, average, max of each) and a crosshair
function chart(st, col, d, cfg, ends, main) {
  const all = [...st.max, ...st.avg].filter((v) => v != null);
  const top = d.max === 100 ? 100 : Math.max(10, ...all) * 1.1;
  return lineChart(groupSeries(st, col, main), { top, unit: d.unit, digits: 0, times: st.times,
    th: cfg.agg === "over" ? [] : [cfg.warn, cfg.crit], ends, band: [st.min, st.max], col });
}

