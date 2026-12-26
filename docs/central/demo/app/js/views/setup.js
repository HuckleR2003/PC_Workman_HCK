// First configuration: "Quick" (3 questions) or "Step by step" (7 steps and a summary).
// Every step has its own address (#/setup?mode=steps&step=3), so the header Back and the
// Back button in the wizard walk through the steps. Answers wait in a draft in this window;
// each step is checked by the server on Next (dry run) and nothing is saved before Save.
import { roomName, t } from "../i18n.js";
import { api, loadConfig, onFleet, pollOnce, setConfig, startPolling, store } from "../store.js";
import { esc, shell, updateBadges } from "../shell.js";
import { fieldHtml, readSection, saveSection, showErrors } from "../form.js";
import { go } from "../nav.js";
import { chosen, licenceCheckHtml, loadLicenceCheck, wireLicenceCheck } from "../licencecheck.js";
import { AGENT_PORT, fwLine, fwPort, fwProfilesHtml } from "../firewall.js";
import { simNote } from "../simbadge.js";

const STEPS = { steps: ["place", "rooms", "network", "agents", "alerts", "notify", "retention", "licence", "summary"], quick: ["place", "network", "alerts", "licence", "summary"] };
const SAVE_ORDER = ["place", "rooms", "network", "agents", "alerts", "notify", "retention"];
export const PRESETS = {
  calm: { temp_over_norm: 20, disk_warn: 95, disk_crit: 99, uptime_days: 21 },
  balanced: { temp_over_norm: 15, disk_warn: 90, disk_crit: 98, uptime_days: 14 },
  sensitive: { temp_over_norm: 10, disk_warn: 80, disk_crit: 95, uptime_days: 7 },
};
const KEY = "pcwc.setup";
const THRESHOLD_CODES = new Set(["disk_almost_full", "long_uptime", "cpu_over_normal", "unexpected_restart"]);

// How many PCs would need attention today with thresholds `th` (the same rules as the server).
export function attentionWith(th, machines) {
  return machines.filter((m) => m.paired && m.online).filter((m) =>
    m.disk >= th.disk_warn || m.uptime_h >= th.uptime_days * 24
    || (!m.learning_day && m.cpu_temp - m.cpu_temp_normal >= th.temp_over_norm)
    || m.issues.some((i) => !THRESHOLD_CODES.has(i.code) || (i.code === "unexpected_restart" && th.unexpected_restart))).length;
}

function loadDraft() {
  try { return JSON.parse(sessionStorage.getItem(KEY) || "null"); } catch { return null; }
}
const saveDraft = (d) => sessionStorage.setItem(KEY, JSON.stringify(d));
function freshDraft() {
  const v = JSON.parse(JSON.stringify(store.config.values));
  return { values: v, preset: "balanced", stationsText: "", stationsCount: 0 };
}

export async function setupView(params) {
  const content = shell("central", t("centralSettings"), t("suTitle"));
  await loadConfig();
  if (!store.config) return null;
  const mode = STEPS[params.get("mode")] ? params.get("mode") : null;
  const from = params.get("from") || "";
  const steps = mode ? STEPS[mode] : [];
  const step = Math.min(Math.max(1, Number(params.get("step")) || 1), steps.length || 1);
  const hashFor = (m, n) => `#/setup?mode=${m}&step=${n}${from ? `&from=${from}` : ""}`;
  const unsub = onFleet(() => updateBadges());
  startPolling();
  if (params.get("done") === "1") return renderDone(content, unsub);
  let draft = loadDraft();
  if (!draft) { draft = freshDraft(); saveDraft(draft); }
  if (!mode) {
    content.innerHTML = `<div class="su"><div class="su-intro"><p>${t("suIntro")}</p></div><div class="su-modes">
      <a class="card su-mode" data-fresh href="${hashFor("quick", 1)}"><span class="su-ic">⚡</span><b>${t("suQuick")}</b><span>${t("suQuickSub")}</span><span class="btn primary">${t("suChoose")} →</span></a>
      <a class="card su-mode" data-fresh href="${hashFor("steps", 1)}"><span class="su-ic">☰</span><b>${t("suSteps")}</b><span>${t("suStepsSub")}</span><span class="btn">${t("suChoose")} →</span></a></div></div>`;
    content.querySelectorAll("[data-fresh]").forEach((a) => a.addEventListener("click", () => saveDraft(freshDraft())));
    return unsub;
  }

  const name = steps[step - 1];
  const v = draft.values;
  const total = steps.length;
  content.innerHTML = `<div class="su">
    <ol class="su-prog" aria-label="${t("suStepOf", { n: step, all: total })}">${steps.map((s, i) => `<li class="${i + 1 < step ? "done" : i + 1 === step ? "on" : ""}">
      ${i + 1 < step ? `<a href="${hashFor(mode, i + 1)}">` : "<span>"}<i>${i + 1 < step ? "✓" : i + 1}</i><em>${t(s === "summary" ? "suSummary" : "suS_" + s)}</em>${i + 1 < step ? "</a>" : "</span>"}</li>`).join("")}</ol>
    <div class="card su-step" id="suStep" data-step="${name}"><div class="su-h"><span class="mini">${t("suStepOf", { n: step, all: total })} · ${t(mode === "quick" ? "suQuick" : "suSteps")}</span>
      <h2>${mode === "quick" ? t({ place: "suQ1", network: "suQ2", alerts: "suQ3", licence: "suS_licence" }[name] || "suSummary") : t(name === "summary" ? "suSummary" : "suS_" + name)}</h2>
      <p class="su-what">${name === "summary" ? t("suSumSub") : t("suW_" + name)}</p></div>
      <div class="su-body" id="suBody"></div>
      <div class="su-foot"><button class="btn" id="suPrev">← ${t("suPrev")}</button><span class="cf-err" id="suErr" role="alert"></span>
        ${name === "summary" ? `<button class="btn primary" id="suSave">${t("suSave")}</button>` : `<button class="btn primary" id="suNext">${t("suNext")} →</button>`}</div></div></div>`;
  const body = document.getElementById("suBody");
  const draw = STEP_UI[name];
  draw(body, v, draft, mode);

  document.getElementById("suPrev").onclick = () => { keep(); go(step > 1 ? hashFor(mode, step - 1) : `#/setup${from ? `?from=${from}` : ""}`); };
  function keep() { STEP_READ[name]?.(body, v, draft, mode); saveDraft(draft); }
  const next = document.getElementById("suNext");
  if (next) next.onclick = async () => {
    keep();
    if (name === "licence") {                    // the admin's own decision: no default, nothing preselected
      if (draft.lcAllow == null) { document.getElementById("suErr").textContent = t("lcChoose"); return; }
      const r = await api("/api/licence/check/consent", { allow: draft.lcAllow });
      if (!r.ok) { document.getElementById("suErr").textContent = t("lcErr_" + r.data.error); return; }
      go(hashFor(mode, step + 1));
      return;
    }
    const sections = name === "rooms" ? ["rooms"] : name === "summary" ? [] : [name];
    for (const s of sections) {
      const values = s === "rooms" ? { rooms: v.rooms.rooms } : sectionValues(s, v);
      const r = await saveSection(s, values, true);
      if (!r.ok) { showErrors(body, s, r.fields); document.getElementById("suErr").textContent = t("suSaveErr", { s: t("cs_" + s) }); return; }
    }
    go(hashFor(mode, step + 1));
  };
  const saveBtn = document.getElementById("suSave");
  if (saveBtn) saveBtn.onclick = async () => {
    saveBtn.disabled = true; saveBtn.textContent = t("suSaving");
    for (const s of mode === "quick" ? ["place", "network", "alerts"] : SAVE_ORDER) {
      const values = s === "rooms" ? { rooms: v.rooms.rooms, ...(draft.stationsText ? { stations: draft.stationsText, skip_bad_lines: true } : {}) } : sectionValues(s, v);
      const r = await saveSection(s, values);
      if (!r.ok) {
        saveBtn.disabled = false; saveBtn.textContent = t("suSave");
        document.getElementById("suErr").innerHTML = r.error === "password_first" ? `${t("ce_password_first")} <a href="#/account">${t("ce_password_go")}</a>`
          : `${t("suSaveErr", { s: t("cs_" + s) })} <a href="${hashFor(mode, steps.indexOf(s) + 1)}">${t("suEdit")}</a>`;
        return;
      }
    }
    const r = await api("/api/config/setup_done", { mode });
    if (r.data.config) setConfig(r.data.config);
    sessionStorage.removeItem(KEY);
    await pollOnce();
    go(`#/setup?done=1${from ? `&from=${from}` : ""}`);
  };
  return unsub;
}

// The values one section sends (lists such as recipients included).
function sectionValues(s, v) {
  const fields = Object.keys(store.config.schema[s]);
  const out = Object.fromEntries(fields.map((k) => [k, v[s][k]]));
  if (s === "network") out.allow = v.network.allow;
  if (s === "notify") out.recipients = v.notify.recipients;
  return out;
}

function renderDone(content, unsub) {
  const card = (href, a, b) => `<a class="card su-next" href="${href}"><b>${t(a)}</b><span>${t(b)}</span></a>`;
  content.innerHTML = `<div class="su"><div class="card su-done"><div class="su-ok">✓</div><h2>${t("suDone")}</h2><p>${t("suDoneSub")}</p></div>
    <h3 class="su-wn">${t("suWhatNext")}</h3><div class="su-nexts">${card("#/tests", "suNext1", "suNext1s")}${card("#/rooms", "suNext2", "suNext2s")}
    ${card("#/network", "suNext3", "suNext3s")}${card("#/dashboard", "suNext4", "suNext4s")}</div></div>`;
  return unsub;
}

// ---------------------------------------------------------------- one drawing per step
const radioCards = (name, items, value) => `<div class="su-cards" role="radiogroup">${items.map(([val, title, sub]) =>
  `<label class="su-card ${String(value) === val ? "on" : ""}"><input type="radio" name="${name}" value="${val}" ${String(value) === val ? "checked" : ""}><b>${title}</b>${sub ? `<span>${sub}</span>` : ""}</label>`).join("")}</div>`;
const wireCards = (body, name, onChange) => body.querySelectorAll(`input[name="${name}"]`).forEach((i) => (i.onchange = () => {
  body.querySelectorAll(`input[name="${name}"]`).forEach((x) => x.closest(".su-card").classList.toggle("on", x.checked));
  onChange?.(i.value);
}));

const STEP_UI = {
  place(body, v) {
    body.innerHTML = fieldHtml("place", "name", v.place.name, { placeholder: t("siteName") })
      + `<div class="cf-row"><div class="cf-l"><label>${t("cf_place_kind")}</label><span>${t("ch_place_kind")}</span></div><div class="cf-c">
        ${radioCards("kind", ["school", "office", "lab"].map((k) => [k, t("co_place_kind_" + k)]), v.place.kind)}<p class="mini" id="suEx">${t("suExamples_" + v.place.kind)}</p>
        <div class="cf-err" id="f_place_kind_e"></div></div></div>`;
    wireCards(body, "kind", (k) => (body.querySelector("#suEx").textContent = t("suExamples_" + k)));
  },
  rooms(body, v, draft) {
    const c = store.config, saved = v.rooms.rooms;
    body.innerHTML = `<table class="tbl cf-rooms"><thead><tr><th>${t("acRooms")}</th><th>${t("rmEdName")}</th><th>${t("rmEdCols")}</th></tr></thead><tbody>
      ${c.known_rooms.map((r) => `<tr data-room="${r}"><td><b>${esc(roomName(r))}</b><span class="mini">${t("rmEdPcs", { n: c.room_pcs[r] })}</span></td>
        <td><input type="text" maxlength="40" data-rname value="${esc(saved[r]?.name || "")}" placeholder="${esc(t("room_" + r))}" aria-label="${t("rmEdName")}"></td>
        <td><select data-rcols aria-label="${t("rmEdCols")}">${[2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((n) => `<option ${(saved[r]?.cols || 6) === n ? "selected" : ""}>${n}</option>`).join("")}</select></td></tr>`).join("")}
      </tbody></table><div class="cf-err" id="f_rooms_rooms_e"></div>
      <div class="imp"><b>${t("csvTitle")}</b><p class="mini">${t("imHint")}</p><textarea id="suCsv" rows="4" placeholder="${t("csvPaste")}\nPC-01;lab1;1">${esc(draft.stationsText)}</textarea>
        <div class="imp-row"><button class="btn sm" id="suCsvPrev">${t("csvPreview")}</button></div><div id="suCsvOut" aria-live="polite"></div></div>`;
    body.querySelector("#suCsvPrev").onclick = async () => {
      const r = await api("/api/config/stations_preview", { text: body.querySelector("#suCsv").value });
      const out = body.querySelector("#suCsvOut");
      if (!r.ok) { out.innerHTML = `<p class="err">${t("ce_" + (r.data.error || "bad_body"))}</p>`; return; }
      draft.stationsCount = r.data.stations.length;
      out.innerHTML = `<div class="imp-res"><b>${t("csvRes", { n: r.data.stations.length, r: r.data.rooms.length })}</b>${r.data.new_rooms.length ? `<span>${t("csvNew", { list: r.data.new_rooms.map(esc).join(", ") })}</span>` : ""}
        ${r.data.errors.map((e) => `<span class="err">${t("csvErr", { line: e.line, err: t("ce_" + e.error) })}</span>`).join("")}</div>`;
    };
  },
  network(body, v) {
    const n = v.network;
    const cons = () => (body.querySelector('input[name="bind"]:checked')?.value === "lan"
      ? t("suLanCons", { addr: esc(body.querySelector("#f_network_lan_address")?.value || "…"), port: body.querySelector("#f_network_port")?.value || n.port }) : t("suLocalCons"));
    body.innerHTML = `<div class="cf-row"><div class="cf-l"><label>${t("cf_network_bind")}</label><span>${t("ch_network_bind")}</span></div><div class="cf-c">
        ${radioCards("bind", [["local", t("suQ2a"), t("suQ2as")], ["lan", t("suQ2b"), t("suQ2bs")]], n.bind)}<div class="cf-err" id="f_network_bind_e"></div></div></div>
      <div id="suLan" ${n.bind === "lan" ? "" : "hidden"}>${fieldHtml("network", "lan_address", n.lan_address, { placeholder: "10.0.1.20" })}</div>
      ${fieldHtml("network", "port", n.port)}
      <p class="su-cons" id="suCons"></p>
      <div class="su-box"><b>${t("suFirewall")}</b><p class="mini">${t("suFwText", { port: AGENT_PORT, page: `<span id="fwPort">${n.port}</span>` })}</p>
        ${fwProfilesHtml()}<code class="su-code" id="fwLine"></code></div>
      <div class="su-box"><b>${t("cf_network_tls")}</b><p class="mini">${t("suTlsText")}</p></div>`;
    const upd = () => {
      const port = body.querySelector("#f_network_port").value || n.port;
      body.querySelector("#suCons").textContent = cons();
      body.querySelector("#fwPort").textContent = fwPort(port, n.port);
      body.querySelector("#fwLine").textContent = fwLine(AGENT_PORT);
    };
    wireCards(body, "bind", (b) => { body.querySelector("#suLan").hidden = b !== "lan"; upd(); });
    body.querySelector("#f_network_port").oninput = upd;
    body.querySelector("#f_network_lan_address").oninput = upd;
    upd();
  },
  agents(body, v) {
    body.innerHTML = `<div class="cf-row"><div class="cf-l"><label>${t("cf_agents_pairing")}</label><span>${t("ch_agents_pairing")}</span></div><div class="cf-c">
        ${radioCards("pairing", [["code", t("co_agents_pairing_code"), t("suCodeHow")], ["msi", t("co_agents_pairing_msi"), t("suMsiHow")]], v.agents.pairing)}
        <code class="su-code" id="msiLine" ${v.agents.pairing === "msi" ? "" : "hidden"}>msiexec /i PCWorkmanAgent.msi CENTRAL=${esc(v.network.bind === "lan" && v.network.lan_address ? v.network.lan_address : "127.0.0.1")}:${v.network.port} /qn</code>
        <div class="cf-err" id="f_agents_pairing_e"></div>${simNote("pairing")}</div></div>
      ${fieldHtml("agents", "auto_accept", v.agents.auto_accept)}
      <div class="su-box"><div class="su-arr-h"><b>${t("suAppear")}</b><span class="mini" id="arrN"></span><button class="btn sm" id="arrGo">${t("suAppearGo")}</button></div>
        <div class="su-arr" id="arr" aria-live="polite"></div></div>`;
    wireCards(body, "pairing", (p) => (body.querySelector("#msiLine").hidden = p !== "msi"));
    let timer = null;
    body.querySelector("#arrGo").onclick = () => {
      clearInterval(timer);
      const ms = (store.fleet?.machines || []).filter((m) => m.agent !== "never");
      const box = body.querySelector("#arr");
      box.innerHTML = "";
      let i = 0;
      timer = setInterval(() => {
        if (!document.body.contains(box) || i >= ms.length) { clearInterval(timer); body.querySelector("#arrGo").textContent = t("suAppearAgain"); return; }
        const m = ms[i++];
        box.insertAdjacentHTML("beforeend", `<span class="chip st-${m.state}">${m.name}</span>`);
        body.querySelector("#arrN").textContent = t("suAppearN", { n: i, all: store.fleet.machines.length });
      }, 90);
    };
  },
  alerts(body, v, draft, mode) {
    // the fleet may not have arrived yet when this step is the first page opened: draw again when it does
    if (!store.fleet) pollOnce().then(() => document.body.contains(body) && STEP_UI.alerts(body, v, draft, mode));
    const f = store.fleet;
    const now = f ? f.counts.warn + f.counts.crit : 0;
    if (mode === "quick") {
      body.innerHTML = radioCards("preset", [["calm", t("suQ3calm"), t("suQ3calms")], ["balanced", t("suQ3bal"), t("suQ3bals")], ["sensitive", t("suQ3sen"), t("suQ3sens")]], draft.preset)
        + `<p class="su-cons" id="suEff"></p>`;
      const eff = (p) => (body.querySelector("#suEff").textContent = f ? t("suEffect", { n: attentionWith({ ...v.alerts, ...PRESETS[p] }, f.machines), m: now }) : "");
      wireCards(body, "preset", (p) => { draft.preset = p; eff(p); });
      eff(draft.preset);
      return;
    }
    body.innerHTML = ["temp_over_norm", "disk_warn", "disk_crit", "uptime_days", "unexpected_restart"].map((k) => fieldHtml("alerts", k, v.alerts[k])).join("") + `<p class="su-cons" id="suEff"></p>`;
    const eff = () => {
      const th = { ...v.alerts, ...readSection(body, "alerts") };
      body.querySelector("#suEff").textContent = f ? t("suEffect", { n: attentionWith(th, f.machines), m: now }) : "";
    };
    body.querySelectorAll("[data-f]").forEach((el) => (el.oninput = el.onchange = eff));
    eff();
  },
  notify(body, v) {
    const row = (p = { name: "", email: "" }) => `<div class="rcp-row"><input type="text" maxlength="40" placeholder="${t("nfName")}" value="${esc(p.name)}" data-rn aria-label="${t("nfName")}">
      <input type="email" maxlength="120" placeholder="${t("nfEmail")}" value="${esc(p.email)}" data-re aria-label="${t("nfEmail")}"><button class="btn sm" data-rx aria-label="${t("nfRemove")}">✕</button></div>`;
    body.innerHTML = ["min_state", "bell", "email"].map((k) => fieldHtml("notify", k, v.notify[k])).join("")
      + `<div class="cf-row"><div class="cf-l"><label>${t("cf_notify_recipients")}</label></div><div class="cf-c"><div class="rcp" id="rcp">${v.notify.recipients.map(row).join("")}</div>
        <button class="btn sm" id="rcpAdd">+ ${t("nfAdd")}</button><div class="cf-err" id="f_notify_recipients_e"></div></div></div>`;
    const wire = () => body.querySelectorAll("[data-rx]").forEach((b) => (b.onclick = () => b.closest(".rcp-row").remove()));
    body.querySelector("#rcpAdd").onclick = () => { body.querySelector("#rcp").insertAdjacentHTML("beforeend", row()); wire(); };
    wire();
  },
  retention(body, v) {
    body.innerHTML = fieldHtml("retention", "days", v.retention.days) + `<div class="rt-est" id="rtEst"></div>`;
    const est = () => {
      const days = Number(body.querySelector("[data-f='retention.days']").value), rows = store.config.estimates;
      const cur = rows.find((r) => r.days === days);
      body.querySelector("#rtEst").innerHTML = `<b>${t("rtEstimate", { mb: cur.mb, pcs: cur.pcs })}</b><table class="tbl rt-t"><thead><tr><th>${t("rtTable")}</th>${rows.map((r) => `<th class="${r.days === days ? "on" : ""}">${r.days}</th>`).join("")}</tr></thead>
        <tbody><tr><td>${t("rtSize")}</td>${rows.map((r) => `<td class="${r.days === days ? "on" : ""}">${r.mb} MB</td>`).join("")}</tr></tbody></table>`;
    };
    body.querySelector("[data-f='retention.days']").onchange = est;
    est();
  },
  async licence(body, v, draft) {
    body.innerHTML = `<p class="mini">${t("loading")}</p>`;
    const p = await loadLicenceCheck();
    if (!p) return;
    if (draft.lcAllow == null && p.consent != null) draft.lcAllow = p.consent;
    body.innerHTML = licenceCheckHtml({ ...p, consent: draft.lcAllow ?? null }, { setup: true });
    wireLicenceCheck(body, { setup: true });
  },
  summary(body, v, draft, mode) {
    const steps = STEPS[mode];
    const link = (s) => `<a class="btn sm" href="#/setup?mode=${mode}&step=${steps.indexOf(s) + 1}">${t("suEdit")}</a>`;
    const yes = (b) => (b ? "✓" : "✕");
    const groups = {
      licence: [[t("lcTitle"), draft.lcAllow === true ? t("lcYes") : draft.lcAllow === false ? t("lcNo") : t("lcAsk")]],
      place: [[t("cf_place_name"), esc(v.place.name || t("siteName"))], [t("cf_place_kind"), t("co_place_kind_" + v.place.kind)]],
      rooms: [[t("acRooms"), store.config.known_rooms.map((r) => esc(v.rooms.rooms[r]?.name || roomName(r))).join(", ")], ...(draft.stationsText ? [[t("csvTitle"), t("csvStations", { n: draft.stationsCount || "?" })]] : [])],
      network: [[t("cf_network_bind"), t("co_network_bind_" + v.network.bind) + (v.network.bind === "lan" ? ` · ${esc(v.network.lan_address)}` : "")], [t("cf_network_port"), v.network.port], [t("cf_network_tls"), t("co_network_tls_" + v.network.tls)]],
      agents: [[t("cf_agents_pairing"), t("co_agents_pairing_" + v.agents.pairing)], [t("cf_agents_auto_accept"), yes(v.agents.auto_accept)]],
      alerts: mode === "quick" ? [[t("suQ3"), t({ calm: "suQ3calm", balanced: "suQ3bal", sensitive: "suQ3sen" }[draft.preset])]]
        : [[t("cf_alerts_temp_over_norm"), v.alerts.temp_over_norm + " °C"], [t("cf_alerts_disk_warn"), v.alerts.disk_warn + "%"], [t("cf_alerts_disk_crit"), v.alerts.disk_crit + "%"],
          [t("cf_alerts_uptime_days"), v.alerts.uptime_days + " " + t("cu_alerts_uptime_days")], [t("cf_alerts_unexpected_restart"), yes(v.alerts.unexpected_restart)]],
      notify: [[t("cf_notify_min_state"), t("co_notify_min_state_" + v.notify.min_state)], [t("cf_notify_recipients"), v.notify.recipients.map((p) => esc(p.name)).join(", ") || t("nfNone")]],
      retention: [[t("cf_retention_days"), t("co_retention_days", { n: v.retention.days }) + " · " + t("rtEstimate", { mb: store.config.estimates.find((r) => r.days === Number(v.retention.days))?.mb, pcs: store.config.estimate.pcs })]],
    };
    body.innerHTML = `<div class="su-sum">${steps.filter((s) => s !== "summary").map((s) => `<div class="su-sg"><div class="su-sg-h"><b>${t("suS_" + s)}</b>${link(s)}</div>
      <dl>${groups[s].map(([k, val]) => `<dt>${k}</dt><dd>${val}</dd>`).join("")}</dl></div>`).join("")}</div>`;
  },
};

// Reading a step back into the draft (Next, Back and the progress links keep the answers).
const STEP_READ = {
  licence(body, v, draft) { const c = chosen(body); if (c != null) draft.lcAllow = c; },
  place(body, v) { Object.assign(v.place, readSection(body, "place")); v.place.kind = body.querySelector('input[name="kind"]:checked')?.value || v.place.kind; },
  rooms(body, v, draft) {
    body.querySelectorAll("tr[data-room]").forEach((tr) => { v.rooms.rooms[tr.dataset.room] = { name: tr.querySelector("[data-rname]").value, cols: Number(tr.querySelector("[data-rcols]").value) }; });
    draft.stationsText = body.querySelector("#suCsv").value;
  },
  network(body, v) { Object.assign(v.network, readSection(body, "network")); v.network.bind = body.querySelector('input[name="bind"]:checked')?.value || v.network.bind; },
  agents(body, v) { Object.assign(v.agents, readSection(body, "agents")); v.agents.pairing = body.querySelector('input[name="pairing"]:checked')?.value || v.agents.pairing; },
  alerts(body, v, draft, mode) {
    if (mode === "quick") Object.assign(v.alerts, PRESETS[draft.preset]);
    else Object.assign(v.alerts, readSection(body, "alerts"));
  },
  notify(body, v) {
    Object.assign(v.notify, readSection(body, "notify"));
    v.notify.recipients = [...body.querySelectorAll(".rcp-row")].map((r) => ({ name: r.querySelector("[data-rn]").value, email: r.querySelector("[data-re]").value })).filter((p) => p.name.trim() || p.email.trim());
  },
  retention(body, v) { Object.assign(v.retention, readSection(body, "retention")); },
};
