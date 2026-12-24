// Sites: every school in one view. This Central is live; the other sites are simulated, each
// with its own fleet (several sites in one view, as the product will gather them).
import { roomName, shortText, t } from "../i18n.js";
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
  const sel = params.get("id") || "";
  const sort = params.get("sort") || "state";
  const content = shell("sites", t("sitesTitle"), sel ? t("city_" + sel) : t("sitesTitle"));
  setActions(`<span class="ro-chip">${t("simulated")}</span> ${help("sites")}`, [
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
