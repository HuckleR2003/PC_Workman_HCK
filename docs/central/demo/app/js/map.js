// The small location map on the Overview: the world or Poland, drawn from an offline file
// (Natural Earth 1:110m, public domain; tools/make_map.py builds it). Nothing is fetched from outside.
// This Central's own site uses live counts; the other cities are simulated sites, each with its own fleet (/api/sites).
import { t } from "./i18n.js";
import { api, store } from "./store.js";

let data = null, sites = null, sitesAt = 0;
export async function mapData() {
  if (!data) { const r = await api("/api/map"); data = r.ok && r.data.countries ? r.data : null; }
  await loadSites();
  return data;
}
export async function loadSites(force = false) {
  if (!force && sites && Date.now() - sitesAt < 10000) return sites;
  const r = await api("/api/sites");
  if (r.ok) { sites = r.data; sitesAt = Date.now(); }
  return sites;
}

export const CITIES = [
  { id: "waw", lat: 52.23, lon: 21.01, home: true },
  { id: "krk", lat: 50.06, lon: 19.94 },
  { id: "gdn", lat: 54.35, lon: 18.65 },
  { id: "wro", lat: 51.11, lon: 17.04 },
  { id: "ber", lat: 52.52, lon: 13.4 },
];

// x = lon*10, y = -lat*10; the Poland view squeezes longitude by cos(52°) so the country keeps its shape
const VIEWS = {
  pl: { kx: 0.616, box: [11.5, 26.5, 48.6, 55.4] },
  world: { kx: 1, box: [-170, 190, -58, 84] },
};

export function siteOf(c) {
  if (!c.home) {
    const s = sites?.sites.find((x) => x.id === c.id);
    return s ? { pcs: s.pcs, crit: s.crit, warn: s.warn, off: s.off, quiet_h: s.quiet_h, state: s.state } : { pcs: 0, crit: 0, warn: 0, off: 0, state: "grey" };
  }
  const ms = store.fleet?.machines || [];
  const n = (s) => ms.filter((m) => m.state === s).length;
  const crit = n("crit"), warn = n("warn"), off = n("grey");
  return { pcs: ms.length, crit, warn, off, state: crit ? "crit" : warn ? "warn" : ms.length && off === ms.length ? "grey" : "ok" };
}

export function mapHtml(geo, view, sel) {
  const v = VIEWS[view] || VIEWS.pl, [lo0, lo1, la0, la1] = v.box;
  const x0 = lo0 * 10 * v.kx, w = (lo1 - lo0) * 10 * v.kx, y0 = -la1 * 10, h = (la1 - la0) * 10;
  const paths = geo.countries.map((c) => `<path d="${c.d}" class="${c.a2 === "PL" ? "pl" : ""}"/>`).join("");
  const dots = CITIES.map((c) => {
    const s = siteOf(c), x = ((c.lon * 10 * v.kx - x0) / w) * 100, y = ((-c.lat * 10 - y0) / h) * 100;
    if (x < 0 || x > 100 || y < 0 || y > 100) return "";
    return `<button class="map-dot ${s.state} ${c.home ? "home" : "ex"} ${sel === c.id ? "sel" : ""}" data-city="${c.id}" style="left:${x.toFixed(2)}%;top:${y.toFixed(2)}%"
      title="${t("city_" + c.id)}: ${t("mapPcs", { n: s.pcs })}${c.home ? "" : " · " + t("mapExample")}" aria-label="${t("city_" + c.id)}"><i></i>${view === "pl" || c.home ? `<span>${t("city_" + c.id)}</span>` : ""}</button>`;
  }).join("");
  return `<div class="map-box" style="aspect-ratio:${(w / h).toFixed(3)}">
      <svg viewBox="${x0.toFixed(1)} ${y0} ${w.toFixed(1)} ${h}" preserveAspectRatio="xMidYMid meet" aria-hidden="true"><g transform="scale(${v.kx} 1)">${paths}</g></svg>${dots}</div>`;
}

export function siteLine(id) {
  const c = CITIES.find((x) => x.id === id) || CITIES[0], s = siteOf(c);
  const parts = [t("mapPcs", { n: s.pcs })];
  if (s.crit) parts.push(`<span class="st-crit">${t("stCrit")}: ${s.crit}</span>`);
  if (s.warn) parts.push(`<span class="st-warn">${t("stWarn")}: ${s.warn}</span>`);
  if (s.off) parts.push(`${t("mapOff")}: ${s.off}`);
  if (s.quiet_h) parts.push(`<span class="st-grey">${t("siQuiet", { h: s.quiet_h })}</span>`);
  return `<b>${t("city_" + c.id)}</b> <span class="mini">${c.home ? t("mapHome") : t("mapExample")}</span> · ${parts.join(" · ")}`
    + (c.home ? ` <a href="#/fleet">${t("mapOpen")} →</a>` : ` <a href="#/sites?id=${c.id}">${t("siOpen")} →</a>`);
}
