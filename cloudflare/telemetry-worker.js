// ─────────────────────────────────────────────────────────────────────────────
// PC Workman — anonymous telemetry sink (Cloudflare Worker)
// ─────────────────────────────────────────────────────────────────────────────
// Receives the anonymous snapshot from the desktop app and stores only an
// allow-listed set of fields. It never stores IP addresses or anything personal.
//
// DEPLOY (one time):
//   1. Cloudflare dashboard → Workers & Pages → Create → Worker. Paste this file.
//   2. Create a KV namespace (Storage & Databases → KV), e.g. "pcworkman_telemetry".
//   3. Worker → Settings → Variables → KV Namespace Bindings:
//        Variable name: TELEMETRY   →   your KV namespace.
//   4. Deploy. Copy the Worker URL (e.g. https://telemetry.pcworkman.dev/collect
//      via a custom route, or the workers.dev URL).
//   5. Put that URL in  core/telemetry.py → ENDPOINT.
//
// UPDATE 2026-11-15 (paste and Deploy again):
//   - "kind" and "session_id" are kept. Since 1.8.7 a session sends three
//     kinds of report: "start", "heartbeat" (every hour) and "end" (on exit,
//     with the real session length). Before, the only report went out 2 s
//     after launch, so session_min was always 0.
//   - Keys start with the DATE: 2026-11-15:<install_id>:<ms>. The KV list in
//     the dashboard is sorted by key; with the install id first, old and new
//     reports were mixed alphabetically and the first page looked like June.
//     Now "Search keys by prefix" with a date shows exactly that day.
//     Reports stored before this update keep their old keys.
//
// UPDATE 2026-11-16 (paste and Deploy again, BEFORE releasing 1.8.8):
//   - "screens" is kept: up to 4 monitors as {w, h, hz, scale, primary}.
//     Without this redeploy the Worker silently drops the field.
// UPDATE 2026-12-09 (paste and Deploy again, BEFORE releasing 2.0.0):
//   - Hardware only. "ts", "kind", "session_id" and "session_min" are no
//     longer kept, also from older app versions that still send them. 2.0.0
//     sends one report a day at most, with a hashed install id and "schema": 2.
//   - Every text is cut to 120 characters, lists to 4 items, and a body
//     over 8 KB is refused, so nothing unexpected can be stored.
//   - Reports expire after 365 days (was ~13 months).
// ─────────────────────────────────────────────────────────────────────────────

const ALLOWED = [
  "schema", "install_id", "app_version", "os", "country",
  "cpu", "cpu_cores", "gpu", "ram_gb", "ram_mhz", "disks", "motherboard",
  "screens",
];
const MAX_BODY = 8 * 1024;
const MAX_TEXT = 120;
const MAX_LIST = 4;

// Keep only plain values: short strings, numbers, booleans, and short lists
// of small objects made of those. Anything else is dropped.
function tidy(v, depth = 0) {
  if (typeof v === "string") return v.slice(0, MAX_TEXT);
  if (typeof v === "number") return Number.isFinite(v) ? v : 0;
  if (typeof v === "boolean") return v;
  if (depth === 0 && Array.isArray(v)) {
    return v.slice(0, MAX_LIST).map((x) => tidy(x, 1)).filter((x) => x !== undefined);
  }
  if (depth === 1 && v && typeof v === "object" && !Array.isArray(v)) {
    const o = {};
    for (const [k, x] of Object.entries(v).slice(0, 8)) {
      const y = tidy(x, 2);
      if (y !== undefined && typeof y !== "object") o[k.slice(0, 16)] = y;
    }
    return o;
  }
  return undefined;
}

export default {
  async fetch(request, env) {
    if (request.method !== "POST") {
      return new Response("PC Workman telemetry", { status: 405 });
    }

    let body;
    try {
      const text = await request.text();
      if (text.length > MAX_BODY) return new Response("too large", { status: 413 });
      body = JSON.parse(text);
    } catch {
      return new Response("bad json", { status: 400 });
    }
    if (!body || typeof body !== "object" || !body.install_id) {
      return new Response("missing fields", { status: 400 });
    }

    // Server-side allow-list: keep ONLY known fields, drop anything unexpected.
    const clean = {};
    for (const k of ALLOWED) {
      if (!(k in body)) continue;
      const v = tidy(body[k]);
      if (v !== undefined) clean[k] = v;
    }
    clean.received = Date.now();   // server time only — no IP, no headers stored

    try {
      const day = new Date(clean.received).toISOString().slice(0, 10);
      const id = String(clean.install_id || "").slice(0, 64);
      if (!id) return new Response("missing fields", { status: 400 });
      const key = `${day}:${id}:${clean.received}`;
      await env.TELEMETRY.put(key, JSON.stringify(clean), {
        expirationTtl: 60 * 60 * 24 * 365,   // auto-expire after a year
      });
    } catch (e) {
      return new Response("store error", { status: 500 });
    }

    return new Response(null, { status: 204 });
  },
};
