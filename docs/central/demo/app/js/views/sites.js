// Sites: every school in one view. This Central is live; the other sites are simulated, each
// with its own fleet (several sites in one view, as the product will gather them).
import { num, roomName, shortText, t } from "../i18n.js";
import { download, stamp, toCsv } from "../csv.js";
import { api, onFleet, startPolling } from "../store.js";
import { esc, setActions, shell, updateBadges } from "../shell.js";
import { help } from "../help.js";
import { replace } from "../nav.js";
import { loadSites, mapData, mapHtml } from "../map.js";

const ST = { ok: "stOk", warn: "stWarn", crit: "stCrit", grey: "stGrey" };
const bar = (s) => {
  const seg = (k, n) => (n ? `<i class="sb-${k}" style="flex:${n}" title="${t(ST[k] || "mapOff")}: ${n}"></i>` : "");
  return `<div class="si-bar">${seg("ok", s.ok)}${seg("warn", s.warn)}${seg("crit", s.crit)}${seg("grey", s.off)}</div>`;
};

export function sitesView(params) {
  if (params.get("view") === "report") return sitesReport(params);
  const sel = params.get("id") || "";
  const sort = params.get("sort") || "state";
  const content = shell("sites", t("sitesTitle"), sel ? t("city_" + sel) : t("sitesTitle"));
  setActions(`<span class="ro-chip">${t("simulated")}</span> ${help("sites")}`, [
    { id: "siReport", label: t("srOpen"), kind: "primary", href: "#/sites?view=report&period=week" },
    { id: "siRefresh", label: t("siRefresh"), run: () => draw(true) },
  ]);
  content.innerHTML = `<div class="sites">
    <div class="si-left"><div class="card"><div class="card-h"><h2>${t("siAll")}</h2><span class="sub" id="siTotal"></span>
      <div class="sg sm" id="siSort" role="group" aria-label="${t("siSortBy")}">
        ${["state", "name", "pcs"].map((k) => `<button class="${sort === k ? "on" : ""}" data-sort="${k}">${t("siSort_" + k)}</button>`).join("")}</div></div>
      <div id="siList" class="si-list"></div><p class="mini pad">${t("siNote")}</p></div></div>
    <div class="si-right"><div class="card"><div class="card-h"><h2>${t("mapTitle")}</h2><span class="sub">${t("mapBigSub")}</span></div>
      <div id="siMap" class="map-body"></div><p class="map-credit">${t("mapCredit")}</p></div>
      <div class="card" id="siDetail"></div></div></div>`;
  let alive = true;
  const order = (rows) => {
    const rank = { crit: 0, warn: 1, grey: 2, ok: 3 };
    return [...rows].sort((a, b) => (a.home ? -1 : b.home ? 1 : 0) || (sort === "name" ? t("city_" + a.id).localeCompare(t("city_" + b.id))
      : sort === "pcs" ? b.pcs - a.pcs : rank[a.state] - rank[b.state]));
  };
  async function draw(force) {
    const [geo, s] = await Promise.all([mapData(), loadSites(force)]);
    if (!alive || !s) return;
    document.getElementById("siTotal").textContent = t("siTotal", { n: s.sites.length, pcs: s.total.pcs, crit: s.total.crit, warn: s.total.warn });
    document.getElementById("siList").innerHTML = order(s.sites).map((x) => `
      <a class="si-row ${x.id === sel ? "on" : ""} st-${x.state}" href="${x.home ? "#/dashboard" : `#/sites?id=${x.id}`}" data-site="${x.id}">
        <span class="dot st-${x.state}"></span>
        <span class="si-name"><b>${esc(x.home ? x.name : t("siBranch", { city: t("city_" + x.id) }))}</b>
          <span class="mini">${t("city_" + x.id)} · ${x.home ? t("mapHome") : t("mapExample")} · ${t(x.rooms === 1 ? "siRoom1" : "siRooms", { n: x.rooms })}</span></span>
        <span class="si-nums"><span>${t("mapPcs", { n: x.pcs })}</span>
          ${x.crit ? `<span class="st-crit">${t("stCrit")}: ${x.crit}</span>` : ""}${x.warn ? `<span class="st-warn">${t("stWarn")}: ${x.warn}</span>` : ""}
          ${x.quiet_h ? `<span class="st-grey">${t("siQuiet", { h: x.quiet_h })}</span>` : x.off ? `<span>${t("mapOff")}: ${x.off}</span>` : ""}</span>
        ${bar(x)}</a>`).join("");
    if (geo) document.getElementById("siMap").innerHTML = mapHtml(geo, "pl", sel || "waw");
    document.querySelectorAll("#siMap [data-city]").forEach((b) => (b.onclick = () => {
      location.hash = b.dataset.city === "waw" ? "#/dashboard" : `#/sites?id=${b.dataset.city}`;
    }));
    await detail();
  }
  async function detail() {
    const el = document.getElementById("siDetail");
    if (!sel) {
      el.innerHTML = `<div class="card-h"><h2>${t("siPick")}</h2></div><p class="pad mini">${t("siPickText")}</p>`;
      return;
    }
    const r = await api(`/api/sites?id=${encodeURIComponent(sel)}`);
    if (!alive) return;
    if (!r.ok) { el.innerHTML = `<p class="pad err">${t("siUnknown")}</p>`; return; }
    const d = r.data, rooms = [...new Set(d.machines.map((m) => m.room))];
    el.innerHTML = `<div class="card-h"><h2>${t("siBranch", { city: t("city_" + d.id) })}</h2><span class="sub">${t("mapExample")}</span></div>
      ${d.quiet_h ? `<div class="si-quiet"><b>${t("siQuietT", { h: d.quiet_h })}</b><p class="mini">${t("siQuietText")}</p></div>` : ""}
      <div class="kpis si-kpis">${[["pcs", t("mapPcs", { n: "" }).trim() || "PC", d.pcs], ["warn", t("stWarn"), d.warn], ["crit", t("stCrit"), d.crit], ["grey", t("mapOff"), d.off]]
        .map(([k, l, n]) => `<div class="kpi k-${k}"><small>${l}</small><b>${n}</b></div>`).join("")}</div>
      ${rooms.map((room) => `<div class="si-room"><div class="mini caps">${esc(roomName(room))}</div><div class="si-dots">${d.machines.filter((m) => m.room === room)
        .map((m) => `<span class="si-pc st-${m.state}" title="${esc(m.name)} · ${t(ST[m.state])}${m.issue ? " · " + esc(shortText(m.issue, m)) : ""}">${esc(m.name.replace("PC-", ""))}</span>`).join("")}</div></div>`).join("")}
      <h3 class="si-h3">${t("siProblems")}</h3>
      ${d.problems.length ? `<ul class="si-probs">${d.problems.map((p) => `<li class="st-${p.state}"><span class="dot st-${p.state}"></span><b>${esc(p.pc)}</b>
        <span>${esc(shortText(p.issue, { name: p.pc, uptime_h: p.uptime_h }))}</span><span class="mini">${esc(roomName(p.room))}</span></li>`).join("")}</ul>`
        : `<p class="mini pad">${d.quiet_h ? t("siNoDataProblems") : t("siNoProblems")}</p>`}
      <p class="mini pad">${t("siReadOnly")}</p>`;
  }
  document.querySelectorAll("#siSort [data-sort]").forEach((b) => (b.onclick = () => replace(`#/sites?${sel ? `id=${sel}&` : ""}sort=${b.dataset.sort}`)));
  draw(false);
  const timer = setInterval(() => draw(true), 8000);
  const unsub = onFleet(() => updateBadges());
  startPolling();
  return () => { alive = false; clearInterval(timer); unsub(); };
}

// One report across every site for the same period: who needs help, problems against the period before,
// drives and replacements. Print it or take the CSV to a meeting.
function sitesReport(params) {
  const period = params.get("period") === "month" ? "month" : "week";
  const content = shell("sites", t("sitesTitle"), t("srRepTitle"));
  setActions(`<span class="ro-chip">${t("simulated")}</span>`, [
    { id: "srBack", label: t("srBack"), kind: "ghost", href: "#/sites" },
  ]);
  content.innerHTML = `<div class="mg"><div class="card mg-tools no-print">
      <div class="mg-seg" role="group" aria-label="${t("mgPeriod")}">${["week", "month"].map((p) => `<a class="${p === period ? "on" : ""}" href="#/sites?view=report&period=${p}">${t(p === "week" ? "mgWeek" : "mgMonth")}</a>`).join("")}</div>
      <span class="mg-sp"></span><button class="btn sm" id="srCsv">CSV</button><button class="btn sm primary" id="srPrint">${t("mgPrint")}</button></div>
    <article class="mg-sheet" id="srSheet"><p class="mini">${t("loading")}</p></article></div>`;
  let alive = true;
  (async () => {
    const r = await api(`/api/sites/report?period=${period}`);
    if (!alive) return;
    const el = document.getElementById("srSheet");
    if (!r.ok) { el.innerHTML = `<p class="mini">${t("r_" + (r.data.error || "net"))}</p>`; return; }
    const d = r.data;
    const name = (x) => (x.home ? esc(x.name) : t("siBranch", { city: t("city_" + x.id) }));
    const cmp = (x) => { const diff = x.problems - x.prev_problems; return Math.abs(diff) / Math.max(1, x.prev_problems) < 0.1 ? t("srSame") : diff > 0 ? t("srMore") : t("srLess"); };
    const worst = [...d.sites].sort((a, b) => b.need / Math.max(1, b.pcs) - a.need / Math.max(1, a.pcs))[0];
    el.innerHTML = `<header class="mg-head"><div><span class="mg-kicker">${t("srKicker")}</span><h2>${t(period === "week" ? "srHeadW" : "srHeadM")}</h2>
        <p>${t("srSites", { n: d.sites.length, pcs: d.total.pcs })}</p></div>
        <div class="mg-brand"><img src="assets/logo_small.svg" width="28" height="28" alt=""><span>PC Workman Central</span></div></header>
      <p class="mg-sum">${t("srSum", { ok: d.total.ok, n: d.total.pcs })}${d.total.availability != null ? " " + t("mgSumAvail", { p: num(d.total.availability, 1) }) : ""}
        ${worst && worst.need ? " " + t("srWorst", { site: name(worst), n: worst.need }) : ""}</p>
      <table class="mg-tbl sr-tbl"><thead><tr><th>${t("srSite")}</th><th>${t("srPcs")}</th><th>${t("mgBigOk")}</th><th>${t("mgBigNeed")}</th><th>${t("mgBigAvail")}</th>
        <th>${t("mgBigProblems")}</th><th>${t("srVsBefore")}</th><th>${t("srTop")}</th><th>${t("mgDisks")}</th><th>${t("mgReplace")}</th></tr></thead><tbody>
        ${d.sites.map((x) => `<tr><td><b>${name(x)}</b>${x.quiet_h ? `<small class="sub2">${t("srQuiet", { h: x.quiet_h })}</small>` : ""}</td><td>${x.pcs}</td><td>${x.ok}</td>
          <td class="${x.need ? "warn" : ""}">${x.need}</td><td>${x.availability != null ? num(x.availability, 1) + "%" : "-"}</td><td>${x.problems}</td>
          <td>${cmp(x)} <small class="mg-was">${t("mgWas", { n: x.prev_problems })}</small></td><td>${x.top ? esc(t("pn_" + x.top)) : "-"}</td><td>${x.disks}</td><td>${x.replace}</td></tr>`).join("")}
        <tr class="sr-total"><td><b>${t("srTotal")}</b></td><td>${d.total.pcs}</td><td>${d.total.ok}</td><td>${d.total.need}</td>
          <td>${d.total.availability != null ? num(d.total.availability, 1) + "%" : "-"}</td><td>${d.total.problems}</td><td><small class="mg-was">${t("mgWas", { n: d.total.prev_problems })}</small></td><td></td><td>${d.total.disks}</td><td>${d.total.replace}</td></tr>
      </tbody></table>
      <p class="mini">${t("srHow")}</p>
      <footer class="mg-foot">${t("srFoot")}</footer>`;
    document.getElementById("srPrint").onclick = () => window.print();
    document.getElementById("srCsv").onclick = () => download(`central_sites_${period}_${stamp()}.csv`,
      toCsv([t("srSite"), t("srPcs"), t("mgBigOk"), t("mgBigNeed"), t("mgBigAvail"), t("mgBigProblems"), t("srBefore"), t("srTop"), t("mgDisks"), t("mgReplace")],
        d.sites.map((x) => [x.home ? x.name : t("siBranch", { city: t("city_" + x.id) }), x.pcs, x.ok, x.need, x.availability ?? "", x.problems, x.prev_problems,
          x.top ? t("pn_" + x.top) : "", x.disks, x.replace])));
  })();
  const unsub = onFleet(() => updateBadges());
  startPolling();
  return () => { alive = false; unsub(); };
}
