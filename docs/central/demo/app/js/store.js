// Talks to Central's local API and keeps the latest fleet snapshot.
// Views never compute fleet states themselves: they read what the server sends.
import { setCustomNames, t } from "./i18n.js";

export async function api(path, body) {
  const opts = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json", "X-Central": "1" }, body: JSON.stringify(body) };
  try {
    const r = await window.pcwDemo.fetch(path, opts);   // web demo: Python in the browser
    const data = await r.json().catch(() => ({}));
    if (r.status === 403 && data.error === "viewer_read_only") window.dispatchEvent(new CustomEvent("pcw-readonly"));
    if (r.status === 507) window.dispatchEvent(new CustomEvent("pcw-save-failed"));     // full disk or a locked file
    return { ok: r.ok, status: r.status, data };
  } catch (e) {
    return { ok: false, status: 0, data: { error: "net" } };
  }
}

const listeners = new Set();
export const store = {
  status: null,        // /api/status
  fleet: null,         // latest /api/fleet snapshot
  receivedAt: 0,
  history: [],         // [{tick, counts, perPc: {name: [cpu, ram, cpu_temp, gpu, state]}}], the last 120 ticks
  dashboards: null,    // /api/dashboards: presets, widgets, the admin's own dashboards, options
  win: new URLSearchParams(location.search).get("win") || "",   // "main" | "welcome" | "" (one browser tab)
};

export function onFleet(fn) { listeners.add(fn); if (store.fleet) fn(store.fleet); return () => listeners.delete(fn); }

let timer = null;
export async function refreshStatus() {
  const r = await api("/api/status");
  if (r.ok) store.status = r.data;
  return store.status;
}

export async function pollOnce() {
  const r = await api("/api/fleet");
  if (r.status === 403 && (r.data.error === "licence_required" || r.data.error === "locked" || r.data.error === "signed_out")) {
    stopPolling();
    if (store.status && r.data.error === "signed_out") store.status.signed_in = false;     // this browser's session ended
    else if (store.status && r.data.error === "locked") { store.status.screen = r.data.screen || { ...store.status.screen, locked: true }; store.status.signed_in = false; }
    else if (store.status) store.status.licence.server_live = false;
    window.dispatchEvent(new Event("pcwc:locked"));   // the router shows the lock or the welcome page
    return null;
  }
  if (!r.ok) return null;
  const f = r.data;
  const last = store.history[store.history.length - 1];
  if (!last || last.tick !== f.tick || last.size !== f.size) {
    const perPc = {};
    for (const m of f.machines) perPc[m.name] = [m.cpu, m.ram, m.cpu_temp, m.gpu, m.state];
    store.history.push({ tick: f.tick, size: f.size, counts: f.counts, perPc });
    if (store.history.length > 120) store.history.shift();
  }
  store.fleet = decorate(f);
  store.receivedAt = Date.now();
  // Group lists were resolved for a fleet of another size: ask again, so every count agrees.
  if (store.dashboards && store.dashboards.size !== f.size && !dashReloading) {
    dashReloading = true;
    loadDashboards().finally(() => { dashReloading = false; });
  }
  listeners.forEach((fn) => fn(store.fleet));
  return store.fleet;
}

export function startPolling() {
  if (timer) return;
  timer = setInterval(pollOnce, 2000);
  (store.history.length < 2 ? loadHistory() : Promise.resolve()).then(pollOnce);
}

// The readings before this page opened, so charts are not empty at first.
export async function loadHistory(points = 120) {
  const r = await api(`/api/history?points=${points}`);
  if (r.ok) store.tickSeconds = r.data.tick_seconds;
  if (r.ok && store.history.length < 2) store.history = r.data.points;
}

const dashListeners = new Set();
let dashReloading = false;
export function onDashboards(fn) { dashListeners.add(fn); if (store.dashboards) fn(store.dashboards); return () => dashListeners.delete(fn); }
export async function loadDashboards() {
  const r = await api("/api/dashboards");
  if (r.ok) setDashboards(r.data);
  return store.dashboards;
}
export function setDashboards(d) { store.dashboards = d; dashListeners.forEach((fn) => fn(d)); }
// Central settings: room and place names reach every page through i18n.
export async function loadConfig() {
  const r = await api("/api/config");
  if (r.ok) setConfig(r.data);
  return store.config;
}
export function setConfig(c) {
  store.config = c;
  const rooms = {};
  for (const [id, x] of Object.entries(c.values.rooms.rooms || {})) if (x.name) rooms[id] = x.name;
  setCustomNames(rooms, c.values.place.name);
}
export function stopPolling() { clearInterval(timer); timer = null; }
export function resetHistory() { store.history = []; }

// Small helpers on a snapshot (presentation only: medians, averages, lookups).
function decorate(f) {
  // "paired" here means reporting: paired and switched on (a PC off since Friday has no readings)
  const paired = f.machines.filter((m) => m.paired && m.online);
  f.paired = paired;
  f.off = f.machines.filter((m) => m.paired && !m.online);
  f.waiting = f.machines.filter((m) => !m.paired && m.pairing === "waiting");
  f.learning = paired.filter((m) => m.learning_day);
  f.byName = Object.fromEntries(f.machines.map((m) => [m.name, m]));
  f.median = (k) => { const v = paired.map((m) => m[k]).sort((a, b) => a - b); return v.length ? v[Math.floor(v.length / 2)] : 0; };
  f.avg = (k) => paired.length ? Math.round(paired.reduce((s, m) => s + m[k], 0) / paired.length) : 0;
  f.issues = paired.flatMap((m) => m.issues.map((i) => ({ issue: i, m })))
    .sort((a, b) => (a.issue.state === b.issue.state ? a.m.id - b.m.id : a.issue.state === "crit" ? -1 : 1));
  return f;
}

// Why a PC above the licence's plan shows no new readings, in the words of its edition.
export const outPlanText = () => t(store.status?.licence?.edition === "free" ? "outPlanWhyFree" : "outPlanWhy");
