// Central and fleet settings: everything the first configuration asked, grouped, with a search,
// "Reset to default" per section and a log of what changed. Network has its own page.
import { has, placeName, roomName, t } from "../i18n.js";
import { help } from "../help.js";
import { api, loadConfig, onFleet, pollOnce, startPolling, store } from "../store.js";
import { esc, shell, updateBadges } from "../shell.js";
import { fieldHtml, readSection, resetSection, saveSection, showErrors, stationImport } from "../form.js";
import { when } from "../when.js";
import { mountPreview } from "../thpreview.js";

const SECTIONS = ["place", "rooms", "agents", "alerts", "notify", "retention"];
const FIELDS = { place: ["name", "kind"], agents: ["pairing", "auto_accept"], alerts: ["temp_over_norm", "disk_warn", "disk_crit", "uptime_days", "unexpected_restart", "confirm_min", "close_min"],
  notify: ["min_state", "bell", "email"], retention: ["days"] };

// "Computer Lab A" -> "computer-lab-a": a room id from its name (letters with accents lose them).
export function roomId(name, taken) {
  let base = name.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/ł/g, "l").replace(/Ł/g, "L").toLowerCase()
    .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 20) || "room";
  if (!/^[a-z0-9]/.test(base)) base = "r" + base;
  let id = base, n = 2;
  while (taken.has(id)) id = `${base}-${n++}`;
  return id;
}

export async function centralView(params) {
  const content = shell("central", t("navSetup"), t("centralSettings"));
  const cfg = await loadConfig();
  if (!cfg) return null;
  const v = () => store.config.values;
  const setupLine = () => store.config.setup.done
    ? t("cs_setupDone", { when: when(store.config.setup.at), mode: t(store.config.setup.mode === "quick" ? "suQuick" : "suSteps") }) : t("suBanner");
  content.innerHTML = `<div class="cf">
    <div class="card cf-top"><div><p>${t("cfIntro")}</p><span class="mini" id="cfSetup">${t("cs_setup")}: ${setupLine()}</span></div>
      <div class="cf-tools"><label class="fc-search cf-search">${'<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>'}
        <input id="cfQ" type="search" placeholder="${t("cfSearch")}" aria-label="${t("cfSearch")}" value="${esc(params.get("q") || "")}"></label>
        <a class="btn primary" href="#/setup?from=central">${t("cfRunSetup")}</a></div></div>
    <p class="mini cf-none" id="cfNone" hidden></p>
    <div class="cf-grid"><div class="cf-col" id="cfCol"></div>
      <aside class="cf-side"><div class="card cf-net"><h2>${t("cs_network")}</h2><p class="mini">${t("cfNetCard")}</p><a class="btn" href="#/network">${t("cfNetGo")} →</a></div>
        <div class="card cf-log"><div class="card-h"><h2>${t("cfLog")}</h2></div><div id="cfLog"></div></div></aside></div></div>`;
  const col = document.getElementById("cfCol");
  col.innerHTML = SECTIONS.map((s) => `<section class="card cf-sec" data-sec="${s}" id="sec_${s}" data-search="${esc((t("cs_" + s) + " " + t("cd_" + s)).toLowerCase())}">
    <div class="cf-h"><h2>${t("cs_" + s)} ${s === "alerts" ? help("hyst") : s === "rooms" ? help("maint") : ""}</h2><p>${t("cd_" + s)}</p></div><div class="cf-body" id="body_${s}"></div>
    <div class="cf-foot"><button class="btn sm primary" data-save="${s}">${t("saveSection")}</button><span class="cf-reset" data-reset-box="${s}"><button class="btn sm" data-reset="${s}">${t("resetSection")}</button></span>
      <span class="cf-msg" id="msg_${s}" role="status"></span></div></section>`).join("");

  let prev = null;                       // the threshold preview under the alerts fields
  function drawSection(s) {
    const body = document.getElementById("body_" + s);
    if (s === "rooms") return drawRooms(body);
    body.innerHTML = FIELDS[s].map((k) => fieldHtml(s, k, v()[s][k], { placeholder: s === "place" && k === "name" ? t("siteName") : "" })).join("")
      + (s === "notify" ? recipientsHtml(v().notify.recipients) : "")
      + (s === "retention" ? `<div class="rt-est" id="rtEst"></div>` : "")
      + (s === "alerts" ? `<div class="tp" id="thPrev" hidden aria-live="polite"></div><div class="th-exc" id="thRules"></div><div class="th-exc" id="thExc"></div>` : "");
    if (s === "notify") bindRecipients(body);
    if (s === "alerts") {
      drawRules(); drawExceptions();
      const sec = document.getElementById("sec_alerts");
      prev = mountPreview(body, document.getElementById("thPrev"), () => readSection(sec, "alerts"), () => v().alerts);
    }
    if (s === "retention") { estimate(); body.querySelector("[data-f='retention.days']").onchange = estimate; }
  }

  // -- rooms: names, seats in a row, rooms from the station list, the import
  let extraRooms = [];
  function drawRooms(body) {
    const c = store.config, known = c.known_rooms, saved = c.values.rooms.rooms;
    const ids = [...known, ...Object.keys(saved).filter((r) => !known.includes(r)), ...extraRooms.filter((r) => !known.includes(r) && !saved[r])];
    const cnt = (r) => c.values.rooms.stations.filter((x) => x.room === r).length;
    body.innerHTML = `<table class="tbl cf-rooms"><thead><tr><th>${t("acRooms")}</th><th>${t("rmEdName")}</th><th>${t("rmEdCols")}</th><th></th></tr></thead><tbody>
      ${ids.map((r) => `<tr data-room="${r}"><td><b>${esc(r)}</b><span class="mini">${known.includes(r) ? t("rmEdPcs", { n: c.room_pcs[r] }) : t("rmEdPlanned")}${cnt(r) ? " · " + t("csvStations", { n: cnt(r) }) : ""}</span></td>
        <td><input type="text" maxlength="40" data-rname value="${esc(saved[r]?.name || "")}" placeholder="${esc(known.includes(r) ? t("room_" + r) : r)}" aria-label="${t("rmEdName")}: ${esc(r)}"></td>
        <td><select data-rcols aria-label="${t("rmEdCols")}">${[2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((n) => `<option ${(saved[r]?.cols || 6) === n ? "selected" : ""}>${n}</option>`).join("")}</select></td>
        <td>${known.includes(r) ? "" : `<button class="btn sm" data-rdel="${r}">${t("rmEdRemove")}</button>`}</td></tr>`).join("")}</tbody></table>
      <div class="cf-err" id="f_rooms_rooms_e" role="alert"></div>
      <div class="cf-add"><input type="text" id="newRoom" maxlength="40" placeholder="${t("rmEdNewName")}" aria-label="${t("rmEdAdd")}"><button class="btn sm" id="addRoom">${t("rmEdAddBtn")}</button></div>
      ${c.values.rooms.stations.length ? `<p class="mini">${t("csvStations", { n: c.values.rooms.stations.length })}</p>` : ""}
      <div id="imp"></div>`;
    body.querySelector("#addRoom").onclick = () => {
      const name = body.querySelector("#newRoom").value.trim();
      if (!name) {
        body.querySelector("#newRoom").focus();
        body.querySelector("#imp").innerHTML = `<p class="err">${t("rmEdNeedName")}</p>`;
        return;
      }
      body.querySelector("#imp").innerHTML = "";
      const id = roomId(name, new Set(ids));
      extraRooms.push(id);
      drawRooms(body);
      body.querySelector(`tr[data-room="${id}"] [data-rname]`).value = name;
    };
    body.querySelectorAll("[data-rdel]").forEach((b) => (b.onclick = async () => {
      extraRooms = extraRooms.filter((x) => x !== b.dataset.rdel);
      if (saved[b.dataset.rdel]) { const r = await saveSection("rooms", { remove_room: b.dataset.rdel }); if (r.ok) { log(); } }
      drawRooms(body);
    }));
    stationImport(body.querySelector("#imp"), () => { drawRooms(body); log(); });
  }
  const readRooms = () => {
    const rooms = {};
    document.querySelectorAll("#body_rooms tr[data-room]").forEach((tr) => {
      rooms[tr.dataset.room] = { name: tr.querySelector("[data-rname]").value, cols: Number(tr.querySelector("[data-rcols]").value) };
    });
    return { rooms };
  };

  // -- exceptions: a room or one PC with its own threshold (closest wins)
  // Per rule: alert (a problem, the bell, e-mail) or only show (on the tile and the PC's page).
  async function drawRules() {
    const el = document.getElementById("thRules"), r = await api("/api/rules");
    if (!el || !r.ok) return;
    el.innerHTML = `<h3>${t("ruT")} ${help("rulemode")}</h3><p class="mini">${t("ruSub")}</p>
      <table class="tbl ru-tbl"><thead><tr><th>${t("thRule")}</th><th class="num">${t("ruNow")}</th><th>${t("ruMode")}</th></tr></thead><tbody>
      ${r.data.rules.map((x) => `<tr class="${x.mode === "show" ? "dim" : ""}"><td>${t("code_" + x.code)}</td><td class="num">${x.now ? t("ruNowN", { n: x.now }) : "·"}</td>
        <td><span class="seg" role="radiogroup" aria-label="${t("code_" + x.code)}">${["alert", "show"].map((m) => `<button type="button" role="radio" aria-checked="${x.mode === m}" class="${x.mode === m ? "on" : ""}" data-rule="${x.code}" data-mode="${m}">${t("ruM_" + m)}</button>`).join("")}</span></td></tr>`).join("")}</tbody></table>
      <p class="mini" id="ruMsg">${t("ruNote")} <a href="#/problems?status=shown">${t("prTab_shown")} →</a></p>`;
    el.querySelectorAll("[data-rule]").forEach((b) => (b.onclick = async () => {
      const res = await api("/api/rules/set", { code: b.dataset.rule, mode: b.dataset.mode });
      if (res.ok) drawRules();
    }));
  }

  async function drawExceptions() {
    const el = document.getElementById("thExc");
    if (!el) return;
    const r = await api("/api/thresholds");
    if (!r.ok) return;
    const KEYS = Object.keys(r.data.fleet), rooms = store.config.known_rooms, pcs = (store.fleet?.machines || []).filter((m) => m.paired).map((m) => m.name);
    const target = (x) => x.scope === "rooms" ? roomName(x.target) : x.target;
    el.innerHTML = `<h3>${t("thExcT")} ${help("inherit")}</h3><p class="mini">${t("thExcSub")}</p>
      ${r.data.exceptions.length ? `<table class="tbl th-tbl"><tbody>${r.data.exceptions.map((x) => `<tr><td><span class="th-src ${x.scope === "rooms" ? "room" : "pc"}">${esc(target(x))}</span></td>
        <td>${t("cf_alerts_" + x.key)}</td><td class="num"><b>${x.value}</b> ${t("cu_alerts_" + x.key)} <span class="mini">${t("thFleetWas", { v: r.data.fleet[x.key] })}</span></td>
        <td><button class="btn sm" data-rs='${JSON.stringify(x)}'>${t("thRestore")}</button></td></tr>`).join("")}</tbody></table>` : `<p class="mini">${t("thExcNone")}</p>`}
      <div class="th-add"><select id="thScope" aria-label="${t("thScope")}"><option value="rooms">${t("thScopeRoom")}</option><option value="pcs">${t("thScopePc")}</option></select>
        <select id="thTarget" aria-label="${t("thTarget")}"></select>
        <select id="thKey" aria-label="${t("thKey")}">${KEYS.map((k) => `<option value="${k}">${t("cf_alerts_" + k)}</option>`).join("")}</select>
        <input id="thVal" type="number" aria-label="${t("thValue")}" value="${r.data.fleet[KEYS[0]]}"><button class="btn sm" id="thAdd">${t("thAdd")}</button></div>
      <div class="cf-err" id="thErr" role="alert"></div>`;
    const sc = el.querySelector("#thScope"), tg = el.querySelector("#thTarget"), key = el.querySelector("#thKey"), val = el.querySelector("#thVal");
    const fill = () => { tg.innerHTML = (sc.value === "rooms" ? rooms : pcs).map((x) => `<option value="${x}">${esc(sc.value === "rooms" ? roomName(x) : x)}</option>`).join(""); };
    fill();
    sc.onchange = fill;
    key.onchange = () => { val.value = r.data.fleet[key.value]; };
    const set = async (body) => {
      const res = await api("/api/thresholds/set", body);
      if (!res.ok) { el.querySelector("#thErr").textContent = t("the_" + res.data.error); return; }
      drawExceptions();
    };
    el.querySelector("#thAdd").onclick = () => set({ scope: sc.value, target: tg.value, key: key.value, value: +val.value });
    el.querySelectorAll("[data-rs]").forEach((b) => (b.onclick = () => { const x = JSON.parse(b.dataset.rs); set({ scope: x.scope, target: x.target, key: x.key, value: null }); }));
  }

  // -- notifications: people on the list (mail goes to the simulated outbox)
  const recipientsHtml = (list) => `<div class="cf-row" data-search="${esc(t("cf_notify_recipients").toLowerCase())}"><div class="cf-l"><label>${t("cf_notify_recipients")}</label></div>
    <div class="cf-c"><div class="rcp" id="rcp">${list.length ? "" : `<p class="mini" id="rcpNone">${t("nfNone")}</p>`}${list.map(rcpRow).join("")}</div>
      <button class="btn sm" id="rcpAdd">+ ${t("nfAdd")}</button><div class="cf-err" id="f_notify_recipients_e" role="alert"></div></div></div>`;
  const rcpRow = (p = { name: "", email: "" }) => `<div class="rcp-row"><input type="text" maxlength="40" placeholder="${t("nfName")}" value="${esc(p.name)}" data-rn aria-label="${t("nfName")}">
    <input type="email" maxlength="120" placeholder="${t("nfEmail")}" value="${esc(p.email)}" data-re aria-label="${t("nfEmail")}"><button class="btn sm" data-rx aria-label="${t("nfRemove")}">✕</button></div>`;
  function bindRecipients(body) {
    const box = body.querySelector("#rcp");
    const wire = () => box.querySelectorAll("[data-rx]").forEach((b) => (b.onclick = () => b.closest(".rcp-row").remove()));
    body.querySelector("#rcpAdd").onclick = () => { body.querySelector("#rcpNone")?.remove(); box.insertAdjacentHTML("beforeend", rcpRow()); wire(); box.lastElementChild.querySelector("input").focus(); };
    wire();
  }
  const readRecipients = () => [...document.querySelectorAll("#rcp .rcp-row")].map((r) => ({ name: r.querySelector("[data-rn]").value, email: r.querySelector("[data-re]").value }))
    .filter((p) => p.name.trim() || p.email.trim());

  function estimate() {
    const el = document.getElementById("rtEst");
    if (!el) return;
    const days = Number(document.querySelector("[data-f='retention.days']").value);
    const rows = store.config.estimates;
    const cur = rows.find((r) => r.days === days) || store.config.estimate;
    el.innerHTML = `<b>${t("rtEstimate", { mb: cur.mb, pcs: cur.pcs })}</b><table class="tbl rt-t"><thead><tr><th>${t("rtTable")}</th>${rows.map((r) => `<th class="${r.days === days ? "on" : ""}">${r.days}</th>`).join("")}</tr></thead>
      <tbody><tr><td>${t("rtSize")}</td>${rows.map((r) => `<td class="${r.days === days ? "on" : ""}">${r.mb} MB</td>`).join("")}</tr></tbody></table>`;
  }

  // -- the log of changes
  const fieldName = (sec, key) => (has(`cf_${sec}_${key}`) ? t(`cf_${sec}_${key}`) : key === "stations" ? t("csvTitle") : key === "rooms" ? t("cs_rooms") : key === "done" ? t("suTitle") : key);
  const valName = (sec, key, val) => (has(`co_${sec}_${key}_${val}`) ? t(`co_${sec}_${key}_${val}`) : val === "" ? "∅" : val);
  function log() {
    const rows = store.config.log;
    document.getElementById("cfLog").innerHTML = rows.length ? `<ol class="cf-logl">${rows.map((x) => `<li><span class="mini">${when(x.at)} · ${has("cs_" + x.section) ? t("cs_" + x.section) : t("suTitle")}</span>
      <b>${esc(fieldName(x.section, x.key))}</b><span>${esc(valName(x.section, x.key, x.old))} → ${esc(valName(x.section, x.key, x.new))}</span><span class="mini">${t("cfBy", { by: esc(x.by) })}</span></li>`).join("")}</ol>`
      : `<p class="mini pad">${t("cfLogEmpty")}</p>`;
  }

  // -- saving and resetting one section
  const msg = (s, text, ok = true) => { const m = document.getElementById("msg_" + s); m.textContent = text; m.className = "cf-msg " + (ok ? "ok" : "bad"); };
  content.querySelectorAll("[data-save]").forEach((b) => (b.onclick = async () => {
    const s = b.dataset.save, sec = document.getElementById("sec_" + s);
    const values = s === "rooms" ? readRooms() : { ...readSection(sec, s), ...(s === "notify" ? { recipients: readRecipients() } : {}) };
    const r = await saveSection(s, values);
    showErrors(sec, s, r.fields);
    if (s === "rooms" && r.fields) document.getElementById("f_rooms_rooms_e").textContent = Object.values(r.fields).map((c) => t("ce_" + c)).join(" ");
    if (!r.ok) return msg(s, "", false);
    if (s === "rooms") extraRooms = [];
    drawSection(s); log();
    if (s === "alerts") { await pollOnce(); const c = store.fleet.counts; msg(s, t("cfSavedCounts", { w: c.warn, c: c.crit })); }
    else msg(s, t("saved"));
    if (s === "place") document.querySelector(".side-site div").innerHTML = `<small>${t("site")}</small>${esc(placeName())} · ${store.status.fleet.size} ${t("pcs")}`;
  }));
  content.querySelectorAll("[data-reset]").forEach((b) => (b.onclick = () => {
    const s = b.dataset.reset, box = content.querySelector(`[data-reset-box="${s}"]`);
    box.innerHTML = `<span class="mini">${t("resetAsk", { s: t("cs_" + s) })}</span><button class="btn sm danger" data-yes>${t("resetSection")}</button><button class="btn sm" data-no>${t("acCancel")}</button>`;
    const restore = () => { box.innerHTML = `<button class="btn sm" data-reset="${s}">${t("resetSection")}</button>`; box.querySelector("[data-reset]").onclick = b.onclick; };
    box.querySelector("[data-no]").onclick = restore;
    box.querySelector("[data-yes]").onclick = async () => {
      const r = await resetSection(s);
      restore();
      if (r.ok) { extraRooms = []; drawSection(s); log(); msg(s, t("saved")); if (s === "alerts") pollOnce(); }
    };
  }));

  // -- search: rows, then whole sections when the title matches
  function search() {
    const q = document.getElementById("cfQ").value.trim().toLowerCase();
    let any = false;
    content.querySelectorAll(".cf-sec").forEach((sec) => {
      const titleHit = !q || sec.dataset.search.includes(q);
      let rowHit = false;
      sec.querySelectorAll(".cf-row").forEach((r) => { const hit = titleHit || r.dataset.search.includes(q); r.hidden = !hit; rowHit ||= hit; });
      if (sec.dataset.sec === "rooms") rowHit = titleHit || sec.querySelector(".cf-body").textContent.toLowerCase().includes(q);
      sec.hidden = !(titleHit || rowHit);
      any ||= !sec.hidden;
    });
    const none = document.getElementById("cfNone");
    none.hidden = any;
    none.textContent = any ? "" : t("cfNoMatch", { q });
  }
  document.getElementById("cfQ").oninput = search;

  SECTIONS.forEach(drawSection);
  log();
  if (params.get("q")) search();
  if (params.get("sec")) document.getElementById("sec_" + params.get("sec"))?.scrollIntoView();
  // ?try=temp_over_norm-25.uptime_days-7: fills the threshold fields (nothing is saved) and shows their preview
  if (params.get("try")) {
    for (const part of params.get("try").split(".")) {
      const [k, val] = part.split("-"), el = document.querySelector(`[data-f="alerts.${k}"]`);
      if (el && /^\d{1,3}$/.test(val || "")) { el.value = val; el.dispatchEvent(new Event("input", { bubbles: true })); }
    }
    setTimeout(() => document.getElementById("thPrev")?.scrollIntoView({ block: "center" }), 1500);
  }
  const unsub = onFleet(() => updateBadges());
  startPolling();
  return unsub;
}
