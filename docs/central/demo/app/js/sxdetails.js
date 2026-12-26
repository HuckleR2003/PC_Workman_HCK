// The cards of the built-in pages for Move (sections.js): default widths, and what "Details" shows for each.
// Details read today's data where the card has data, and always say what the card is and where it comes from.
import { num, reasonText, roomName, stateLabel, t } from "./i18n.js";
import { store } from "./store.js";
import { when } from "./when.js";

const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const pill = (m) => `<span class="pillst ${m.state}">${esc(stateLabel(m.state, m))}</span>`;
const pcLink = (m) => `<a href="#/pc?name=${encodeURIComponent(m.name)}">${esc(m.name)}</a>`;
const pct = (n, of) => (of ? Math.round((n / of) * 100) : 0);
const ORDER = { crit: 0, warn: 1, ok: 2, grey: 3 };

function roomsTable(f) {
  const rooms = [...new Set(f.machines.map((m) => m.room))].sort();
  return {
    head: [t("sxdRoom"), t("pcs"), t("stOk"), t("stWarn"), t("stCrit"), t("stGrey")],
    rows: rooms.map((r) => {
      const ms = f.machines.filter((m) => m.room === r), c = (s) => ms.filter((m) => m.state === s).length;
      return [`<a href="#/rooms?room=${encodeURIComponent(r)}">${esc(roomName(r))}</a>`, ms.length, c("ok"), c("warn"), c("crit"), c("grey")];
    }),
  };
}

function worstTable(ms, n = 12) {
  const bad = ms.filter((m) => m.state !== "ok").sort((a, b) => ORDER[a.state] - ORDER[b.state] || a.id - b.id);
  return {
    head: [t("pcs"), t("sxdRoom"), t("sxdState"), t("sxdWhy")],
    rows: bad.slice(0, n).map((m) => [pcLink(m), esc(roomName(m.room)), pill(m), m.issues[0] ? esc(reasonText(m.issues[0], m)) : ""]),
    more: bad.length > n ? t("sxdMore", { n: bad.length - n }) : "", empty: t("sxdAllOk"),
  };
}

function topTable(ms, key, unit, n = 8) {
  const v = ms.filter((m) => m[key] != null).sort((a, b) => b[key] - a[key]).slice(0, n);
  return { head: ["#", t("pcs"), t("sxdRoom"), t("sxdValue")], rows: v.map((m, i) => [i + 1, pcLink(m), esc(roomName(m.room)), `<b class="num">${m[key]}${unit}</b>`]) };
}

function spreadTable(ms) {
  const row = (label, key, unit) => {
    const v = ms.map((m) => m[key]).filter((x) => x != null).sort((a, b) => a - b);
    if (!v.length) return [label, "", "", ""];
    return [label, `${v[0]}${unit}`, `${v[Math.floor(v.length / 2)]}${unit}`, `${v[v.length - 1]}${unit}`];
  };
  return { head: [t("sxdWhat"), t("sxdMin"), t("sxdMedian"), t("sxdMax")],
    rows: [row("CPU", "cpu", "%"), row("RAM", "ram", "%"), row("GPU", "gpu", "%"), row(t("cpuTemp"), "cpu_temp", " °C"), row(t("sxdDisk"), "disk", "%")] };
}

const f0 = () => store.fleet;

// ---- Overview
export function overviewSections(ctx) {
  return [
    { id: "kpis", w: 12, minW: 6, title: () => t("sxt_kpis"), details() {
      const f = f0(); if (!f) return { text: t("sxd_kpis") };
      const c = f.counts;
      return { text: t("sxd_kpis"), how: t("sxh_kpis"),
        rows: [[t("allPcs"), f.size], [t("healthy"), `${c.ok} (${pct(c.ok, f.size)}%)`], [t("attention"), c.warn], [t("critical"), c.crit], [t("kOff"), f.off.length], [t("kUnpaired"), f.waiting.length]],
        table: roomsTable(f), links: [[t("fleetCenter"), "#/fleet?from=dash"]] };
    } },
    { id: "honey", w: 8, rs: 4, minW: 5, title: () => t("honeyTitle"), details() {
      const f = f0(); if (!f) return { text: t("sxd_honey") };
      return { text: t("sxd_honey"), how: t("sxh_honey"),
        rows: [[t("sxdShown"), f.machines.length], [t("sxdReporting"), f.paired.length], [t("waiting"), f.waiting.length], [t("stOutPlan"), f.machines.filter((m) => m.outside_plan).length]],
        table: worstTable(f.machines), links: [[t("fleetCenter"), "#/fleet?from=dash"], [t("rooms"), "#/rooms"]] };
    } },
    { id: "needs", w: 4, minW: 3, title: () => t("needsToday"), details() {
      const ps = ctx.problems() || [];
      return { text: t("sxd_needs"), how: t("sxh_needs"),
        rows: [[t("sxdOpen"), ps.length], [t("stCrit"), ps.filter((p) => p.severity === "crit").length], [t("stWarn"), ps.filter((p) => p.severity === "warn").length]],
        table: { head: [t("pcs"), t("sxdRoom"), t("sxdWhat"), t("sxdSince")], rows: ps.slice(0, 12).map((p) => [esc(p.pc), esc(roomName(p.room)), esc(t("pn_" + p.code)), esc(when(p.since_at))]), empty: t("nothingToday"),
          more: ps.length > 12 ? t("sxdMore", { n: ps.length - 12 }) : "" },
        links: [[t("problems"), "#/problems"]] };
    } },
    { id: "chg", w: 4, minW: 3, title: () => t("sxt_chg"), details: () => ({ text: t("sxd_chg"), how: t("sxh_chg"), links: [[t("problems"), "#/problems?status=all"], [t("fleetCenter"), "#/fleet?from=dash"]] }) },
    { id: "map", w: 4, minW: 3, title: () => t("mapTitle"), expand: ctx.map, details: () => ({ text: t("sxd_map"), how: t("sxh_map"), links: [[t("sitesTitle"), "#/sites"]] }) },
    { id: "avg", w: 4, minW: 3, title: () => t("avgTitle"), details() {
      const f = f0(); if (!f) return { text: t("sxd_avg") };
      return { text: t("sxd_avg"), how: t("sxh_avg"),
        rows: [[t("fleetCpu"), `${f.avg("cpu")}%`], [t("fleetGpu"), `${f.avg("gpu")}%`], [t("fleetRam"), `${f.avg("ram")}%`], [t("fleetDisk"), `${f.avg("disk")}%`], [t("cool"), `${f.median("cpu_temp")} °C`]],
        table: spreadTable(f.paired), links: [[t("deepmonitor"), "#/deepmonitor"]] };
    } },
  ];
}

// ---- the PC page
function pcRows(m) {
  const d = Math.floor(m.uptime_h / 24);
  return [[t("sxdState"), pill(m)], [t("sxdRoom"), `${esc(roomName(m.room))}, ${t("seat")} ${m.seat}`], [t("sxdModel"), esc(m.model)],
    ["CPU", `${m.cpu}%`], ["RAM", `${m.ram}% · ${m.ram_gb} GB`], ["GPU", `${m.gpu}%`],
    [t("cpuTemp"), `${m.cpu_temp} °C (${t("sxdNormal")} ${m.cpu_temp_normal} °C)`],
    [t("sxdDisk"), `${m.disk}% · ${esc(m.disk_kind)}${m.disk_days ? " · " + t("pcDiskFc", { n: m.disk_days, d: num(m.disk_per_day, 1) }) : ""}`],
    [t("uptime"), `${d ? d + " d " : ""}${m.uptime_h % 24} h`]];
}
export function pcSections(ctx) {
  const m = () => f0()?.byName[ctx.name];
  const issues = (x) => ({ head: [t("sxdWhat"), t("sxdState")], rows: x.issues.map((i) => [esc(reasonText(i, x)), `<span class="pillst ${i.state}">${esc(stateLabel(i.state))}</span>`]), empty: t("sxdAllOk") });
  return [
    { id: "chart", w: 12, minW: 6, title: () => t("sxt_chart"), details() {
      const x = m(); const h = ctx.data?.();
      return { text: t("sxd_chart"), how: t("sxh_chart"), rows: x ? pcRows(x).slice(3) : [],
        table: h?.episodes ? { head: [t("sxdWhat"), t("sxdSince")], rows: h.episodes.slice(-10).reverse().map((e) => [esc(t("pn_" + e.code)), esc(when(e.start))]), empty: t("sxdNoEpisodes") } : null,
        links: [[t("fleetCenter"), `#/fleet?pc=${encodeURIComponent(ctx.name)}`]] };
    } },
    { id: "th", w: 7, minW: 4, title: () => t("thTitle"), details: () => ({ text: t("sxd_th"), how: t("sxh_th"), links: [[t("centralSettings"), "#/central?sec=alerts"]] }) },
    { id: "rs", w: 5, minW: 3, title: () => t("rsTitle"), details() { const x = m(); return { text: t("sxd_rs"), rows: x ? [[t("uptime"), pcRows(x)[8][1]]] : [], links: [[t("problems"), `#/problems?status=all&pc=${encodeURIComponent(ctx.name)}`]] }; } },
    { id: "pr", w: 12, minW: 4, title: () => t("procTitle"), details: () => ({ text: t("sxd_pr"), how: t("sxh_pr") }) },
    { id: "events", w: 12, minW: 6, title: () => t("pcEvents"), details() { const x = m(); return { text: t("sxd_events"), rows: x ? pcRows(x).slice(0, 3) : [], table: x ? issues(x) : null, links: [[t("problems"), `#/problems?status=all&pc=${encodeURIComponent(ctx.name)}`]] }; } },
  ];
}

// ---- DeepMonitor
export function deepSections(ctx) {
  const ms = () => f0()?.paired || [];
  return [
    { id: "compare", w: 8, minW: 5, title: () => t("dmCompare"), details() { const f = f0(); return { text: t("sxd_compare"), how: t("sxh_compare"), table: f ? roomsTable(f) : null, links: [[t("fleetCenter"), "#/fleet?from=dm"]] }; } },
    { id: "diffs", w: 4, minW: 3, title: () => t("diffs"), details() { const f = f0(); return { text: t("sxd_diffs"), table: f ? worstTable(f.paired) : null, links: [[t("problems"), "#/problems"]] }; } },
    { id: "spread", w: 12, minW: 6, title: () => t("spread"), details: () => ({ text: t("sxd_spread"), how: t("sxh_spread"), table: spreadTable(ms()) }) },
    { id: "topn", w: 12, minW: 5, title: () => t("tnTitle"), details: () => ({ text: t("sxd_topn"), table: topTable(ms(), "cpu_temp", " °C", 10) }) },
    { id: "models", w: 7, minW: 4, title: () => t("byModel"), details() {
      const all = ms(), models = [...new Set(all.map((m) => m.model))].sort();
      return { text: t("sxd_models"), table: { head: [t("sxdModel"), t("pcs"), "CPU", t("cpuTemp")], rows: models.map((md) => { const g = all.filter((m) => m.model === md); const a = (k) => Math.round(g.reduce((s, m) => s + m[k], 0) / g.length); return [esc(md), g.length, `${a("cpu")}%`, `${a("cpu_temp")} °C`]; }) } };
    } },
    { id: "upg", w: 5, minW: 3, title: () => t("upgTitle"), details() {
      const all = f0()?.machines.filter((m) => m.paired) || [];
      const why = (m) => [m.disk_kind === "HDD" ? "HDD" : "", m.ram_gb <= 8 ? `${m.ram_gb} GB RAM` : ""].filter(Boolean).join(", ");
      const list = all.filter((m) => why(m));
      return { text: t("sxd_upg"), table: { head: [t("pcs"), t("sxdModel"), t("sxdWhy")], rows: list.slice(0, 15).map((m) => [pcLink(m), esc(m.model), why(m)]), empty: t("sxdNoUpg"), more: list.length > 15 ? t("sxdMore", { n: list.length - 15 }) : "" } };
    } },
    { id: "params", w: 12, minW: 6, title: () => t("params"), details: () => ({ text: t("sxd_params"), how: t("sxh_params"), rows: [[t("sxdReporting"), ms().length]], links: [[t("fleetCenter"), "#/fleet?from=dm"]] }) },
  ];
}

// ---- Reports
export function reportsSections() {
  const hist = () => store.reviews?.history || [];
  return [
    { id: "hero", w: 12, minW: 6, title: () => t("rpHead"), details() {
      const h = hist(), last = h[h.length - 1];
      return { text: t("sxd_hero"), how: t("sxh_hero"), rows: [[t("sxdReviews"), h.length], [t("sxdLastReview"), last?.at ? esc(when(last.at)) : "·"]], links: [[t("rpCfgTitle"), "#/reports?cfg=1"]] };
    } },
    { id: "steps", w: 12, minW: 6, title: () => t("sxt_steps"), details: () => ({ text: t("sxd_steps"), links: [[t("rpCfgTitle"), "#/reports?cfg=1"]] }) },
    { id: "hist", w: 8, minW: 5, title: () => t("rpHistory"), details() { const h = hist(); return { text: t("sxd_hist"), rows: [[t("sxdReviews"), h.length]] }; } },
    { id: "side", w: 4, minW: 3, title: () => t("mgTitle"), details: () => ({ text: t("sxd_side"), links: [[t("mgWeek"), "#/reports?view=mgmt&period=week"], [t("mgMonth"), "#/reports?view=mgmt&period=month"]] }) },
  ];
}
