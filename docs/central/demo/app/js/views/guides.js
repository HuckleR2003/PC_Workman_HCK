// Configuration guides and the feature status list.
//   #/guides          every feature from the registry (features.json) with its status, and the seven guides
//   #/guides?g=mail   one guide, step by step; each step with a check runs it on Central and says what it found
// In the demo a check runs for real where it can (settings, names, password, the command it builds) and says
// "simulated" where it needs the school's server, with what the real check does there.
import { has, t } from "../i18n.js";
import { api } from "../store.js";
import { esc, setActions, shell, toast } from "../shell.js";
import { features, feature, loadFeatures, simBadge, statusLabel, statusShort, txt } from "../simbadge.js";

const ORDER = ["agent", "pairing", "firewall", "https", "hello", "mail", "backup"];
const STATUS_ORDER = ["sim_real", "simulated", "planned", "built"];

// inputs a step can ask for: [type, default, options or placeholder]
const INPUTS = {
  room: ["room"], minutes: ["select", "30", ["10", "30", "60"]], limit: ["number", "30"], network: ["text", "", "10.0.12.0/24"],
  host: ["text", "", "central.school.local"], provider: ["select", "smtp", ["smtp", "m365", "google"]], port: ["number", "587"],
  security: ["select", "starttls", ["starttls", "tls", "none"]], names: ["text", "", "central.school.local, 10.0.0.5"],
  password: ["password", ""], repeat: ["password", ""], folder: ["text", "", "D:\\Backups\\Central"],
  every: ["select", "week", ["day", "week"]], hour: ["number", "18"], keep: ["number", "8"],
};
// a guide's own default and placeholder for a shared input
const PER_GUIDE = { mail: { host: ["", "smtp.school.example"] }, firewall: { port: ["8744"] } };

export function guidesView(params) {
  const g = params.get("g");
  return ORDER.includes(g) ? guideView(g) : listView();
}

async function listView() {
  const content = shell("guides", t("gdTitle"), t("gdTitle"));
  setActions(`<span class="mini">${t("gdListHint")}</span>`, []);
  content.innerHTML = `<p class="pad mini">${t("loading")}</p>`;
  const [r] = await Promise.all([api("/api/guides"), loadFeatures()]);
  if (!r.ok) { content.innerHTML = `<p class="pad err">${t("gdLoadErr")}</p>`; return; }
  const byId = Object.fromEntries(r.data.guides.map((x) => [x.id, x]));
  const cards = ORDER.map((id) => {
    const x = byId[id], n = x.steps.length, d = x.done.length, f = feature(x.feature);
    return `<a class="card gd-card" href="#/guides?g=${id}">
      <div class="gd-card-h"><b>${t("gd_t_" + id)}</b><span class="gd-prog ${d >= n ? "done" : d ? "part" : ""}">${t("gdProg", { d, n })}</span></div>
      <p class="mini">${t("gd_s_" + id)}</p>
      <div class="gd-bar"><i style="width:${Math.round((100 * d) / n)}%"></i></div>
      <span class="gd-go">${d >= n ? t("gdAgain") : d ? t("gdContinue") : t("gdStart")}</span>${f ? `<span class="mini gd-needs">${esc(txt(f.needs))}</span>` : ""}</a>`;
  }).join("");
  const rows = [...features()].sort((a, b) => STATUS_ORDER.indexOf(a.status) - STATUS_ORDER.indexOf(b.status));
  const table = `<table class="tbl gd-tbl"><thead><tr><th>${t("gdFeature")}</th><th>${t("gdStatus")}</th><th>${t("gdNeeds")}</th><th>${t("gdTestsH")}</th><th></th></tr></thead><tbody>
    ${rows.map((f) => `<tr><td><b>${esc(txt(f.name))}</b>${f.status !== "built" ? `<div class="mini">${esc(txt(f.why))}</div>` : ""}</td>
      <td><span class="simpop-st st-${f.status}" title="${esc(statusLabel(f.status))}">${esc(statusShort(f.status))}</span></td>
      <td class="mini">${f.status === "built" ? "" : esc(txt(f.needs))}</td>
      <td class="mini" title="${esc(f.tests.join("\n"))}">${t("simTests", { n: f.tests.length })}</td>
      <td>${f.guide ? `<a class="btn sm" href="#/guides?g=${f.guide}">${t("gdOpen")}</a>` : ""}</td></tr>`).join("")}</tbody></table>`;
  content.innerHTML = `<div class="guides">
    <div class="card gd-intro"><b>${t("gdIntroT")}</b><p class="mini">${t("gdIntro")}</p></div>
    <h2 class="gd-h2">${t("gdGuides")}</h2><div class="gd-cards">${cards}</div>
    <h2 class="gd-h2">${t("gdStatusT")}</h2><div class="card gd-table">${table}</div>
    <p class="mini pad">${t("gdSameFile")}</p></div>`;
}

function inputHtml(g, name, rooms) {
  const [type, def0, extra0] = INPUTS[name];
  const own = PER_GUIDE[g]?.[name] || [];
  const def = own[0] ?? def0, extra = own[1] ?? extra0;
  const label = `<span>${t(has(`gdIn_${g}_${name}`) ? `gdIn_${g}_${name}` : "gdIn_" + name)}</span>`;
  if (type === "room") return `<label>${label}<select data-in="room"><option value="">${t("gdPick")}</option>${rooms.map((x) => `<option>${esc(x)}</option>`).join("")}</select></label>`;
  if (type === "select") return `<label>${label}<select data-in="${name}">${extra.map((o) => `<option value="${o}" ${o === def ? "selected" : ""}>${t("gdOpt_" + name + "_" + o)}</option>`).join("")}</select></label>`;
  return `<label>${label}<input data-in="${name}" type="${type}" value="${esc(def)}" ${extra ? `placeholder="${esc(extra)}"` : ""} autocomplete="off" spellcheck="false"></label>`;
}

function resultHtml(res) {
  const p = { ...res };
  if (Array.isArray(p.names)) p.names = p.names.join(", ");
  if (Array.isArray(p.bad)) p.bad = p.bad.join(", ");
  if (p.every) p.every = t("gdOpt_every_" + p.every);
  const chip = { ok: t("gdR_ok"), warn: t("gdR_warn"), fail: t("gdR_fail"), sim: t("simShort") }[res.state];
  return `<div class="gd-res ${res.state}" role="status"><span class="gd-chip ${res.state}">${chip}</span><span>${esc(t(res.msg, p))}</span>
    ${res.command ? `<div class="gd-cmd"><pre>${esc(res.command)}</pre><button type="button" class="btn sm ghost" data-copy>${t("gdCopy")}</button></div>` : ""}
    ${res.state === "sim" ? `<p class="mini">${t("gdSimWhy")}</p>` : ""}</div>`;
}

async function guideView(g) {
  const content = shell("guides", t("gd_t_" + g), t("gd_t_" + g));
  content.innerHTML = `<p class="pad mini">${t("loading")}</p>`;
  const [r] = await Promise.all([api("/api/guides"), loadFeatures()]);
  if (!r.ok) { content.innerHTML = `<p class="pad err">${t("gdLoadErr")}</p>`; return; }
  const guide = r.data.guides.find((x) => x.id === g), rooms = r.data.rooms;
  let done = new Set(guide.done);
  setActions(`${simBadge(guide.feature)}`, [
    { id: "gdReset", label: t("gdReset"), kind: "ghost", run: async () => { await api("/api/guides/reset", { guide: g }); done = new Set(); draw(); toast(t("gdResetDone")); } },
  ]);
  const results = {};
  function draw() {
    const n = guide.steps.length, first = guide.steps.findIndex((s) => !done.has(s.id));
    content.innerHTML = `<div class="guide">
      <div class="card gd-head"><p>${t("gd_s_" + g)}</p><div class="gd-bar big"><i style="width:${Math.round((100 * done.size) / n)}%"></i></div>
        <span class="mini">${t("gdProg", { d: done.size, n })}</span></div>
      <ol class="gd-steps">${guide.steps.map((s, i) => {
        const st = done.has(s.id) ? "done" : i === first ? "now" : "todo";
        return `<li class="card gd-step ${st}" data-step="${s.id}"><div class="gd-num" aria-hidden="true">${st === "done" ? "✓" : i + 1}</div>
          <div class="gd-body"><h3>${t(`gd_${g}_${s.id}`)}</h3><p class="mini">${t(`gd_${g}_${s.id}_d`, { port: r.data.port })}</p>
            ${s.inputs.length ? `<div class="gd-in">${s.inputs.map((x) => inputHtml(g, x, rooms)).join("")}</div>` : ""}
            <div class="gd-act"><button type="button" class="btn sm ${st === "now" ? "primary" : ""}" data-run="${s.id}">${t(s.check ? (s.check === "sim" ? "gdShow" : "gdCheck") : "gdRead")}</button></div>
            <div class="gd-out">${results[s.id] ? resultHtml(results[s.id]) : ""}</div></div></li>`;
      }).join("")}</ol>
      ${done.size >= n ? `<div class="card gd-fin"><b>${t("gdFinT")}</b><p class="mini">${t("gdFin")}</p><a class="btn sm" href="#/guides">${t("gdAll")}</a></div>` : ""}</div>`;
    content.querySelectorAll("[data-run]").forEach((b) => (b.onclick = () => run(b.dataset.run)));
    content.querySelectorAll("[data-copy]").forEach((b) => (b.onclick = async () => {
      const text = b.previousElementSibling.textContent;
      try { await navigator.clipboard.writeText(text); toast(t("gdCopied")); } catch { getSelection().selectAllChildren(b.previousElementSibling); }
    }));
  }
  async function run(step) {
    const li = content.querySelector(`[data-step="${step}"]`), input = {};
    li.querySelectorAll("[data-in]").forEach((el) => (input[el.dataset.in] = el.value));
    const res = await api("/api/guides/check", { guide: g, step, input });
    results[step] = res.ok ? res.data : { state: "fail", msg: res.data?.error === "viewer_read_only" ? "gdr_viewer" : "gdr_unknown" };
    if (res.ok && res.data.state !== "fail") done.add(step);
    const keep = {};
    content.querySelectorAll("[data-in]").forEach((el) => (keep[el.closest("[data-step]").dataset.step + ":" + el.dataset.in] = el.value));
    draw();
    content.querySelectorAll("[data-in]").forEach((el) => { const k = el.closest("[data-step]").dataset.step + ":" + el.dataset.in; if (k in keep) el.value = keep[k]; });
    content.querySelector(`[data-step="${step}"] .gd-out`)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }
  draw();
}
