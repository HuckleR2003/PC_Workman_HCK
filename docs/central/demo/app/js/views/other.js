// Tests and quality, App settings, Network settings and the "planned" pages.
import { lang, roomName, setLang, t } from "../i18n.js";
import { api, onFleet, pollOnce, refreshStatus, resetHistory, startPolling, store } from "../store.js";
import { I, actAs, keyClick, shell, updateBadges } from "../shell.js";
import { Honeycomb } from "../honeycomb.js";
import { backTarget, nav, openWelcome } from "../nav.js";
import { when } from "../when.js";
import { fillIntro, help, introsOn, setIntros } from "../help.js";
import { mountBackup } from "../backup.js";
import { simNote } from "../simbadge.js";

// The agent checklist: is every agent current, is its clock right, are its readings complete?
function agentChecks(c) {
  const el = document.getElementById("agChecks");
  if (!el || !c) return;
  const row = (key, list, total, fmt) => `<details class="agc ${list.length ? "bad" : "good"}" ${list.length ? "" : ""}><summary>
      <span class="agc-i">${list.length ? "!" : "✓"}</span><b>${t("acK_" + key)}</b><span class="num">${total - list.length}/${total}</span>
      <span class="mini">${list.length ? t("acBad_" + key, { n: list.length, latest: c.latest, s: c.clock_limit_s }) : t("acOk_" + key, { latest: c.latest })}</span></summary>
    ${list.length ? `<ul>${list.map((x) => `<li><a href="#/fleet?pc=${x.pc}&from=tests">${x.pc}</a> <span class="mini">${roomName(x.room)}</span> ${fmt(x)}</li>`).join("")}</ul>
      <p class="mini">${t("acFix_" + key)}</p>` : ""}</details>`;
  el.innerHTML = row("version", c.old, c.n, (x) => `<span>${t("acVer", { v: x.version, latest: c.latest })}</span>`)
    + row("clock", c.clock, c.n_on, (x) => `<span>${t("acClock", { s: x.clock_s })}</span>`)
    + row("complete", c.partial, c.n_on, (x) => `<span>${t("acComplete", { p: x.complete })}</span>`)
    + `<p class="mini pad">${t("acSim")}</p>`;
}

export function testsView() {
  const content = shell("tests", t("tCrumb"), t("tTitle"));
  content.innerHTML = `
  <div class="tests">
    <div class="tests-top">
      <div class="card dashed"><div class="card-h"><h2 class="caps">${t("pqTitle")} ${help("pair")}</h2><span class="sub" id="nNot"></span></div>
        <div class="mini pad">${t("pqSub")}</div>
        <div class="pw" id="pw"></div>
        <div class="pq" id="pq"></div>
        <div class="pad2 two"><a class="btn wide" href="#/network">${t("addBtn")}</a><a class="btn wide" href="#/network?why=1">${t("tWhy")}</a></div></div>
      <div class="card glow"><div class="card-h"><h2 class="caps">${t("availYes")}</h2><span class="sub" id="nYes"></span></div>
        <div class="mini pad">${t("availYesSub")}</div><div class="honey-box" id="hy"></div></div>
    </div>
    <div class="card"><div class="card-h"><h2>${t("agTitle")} ${help("stale")}</h2><span class="sub">${t("agSub")}</span></div><div class="agents" id="agents"></div></div>
    <div class="card"><div class="card-h"><h2>${t("checks")}</h2></div><div class="checks" id="checks"></div></div>
    <div class="card"><div class="card-h"><h2>${t("acTitle")}</h2><span class="sub">${t("acSub")}</span></div><div class="ag-checks" id="agChecks"></div></div>
    <div class="card" id="swCard"></div>
  </div>`;
  const go = (tile) => { if (tile.st !== "plus") location.hash = `#/fleet?pc=${tile.name}&from=dash`; else location.hash = "#/network"; };
  const hy = new Honeycomb(document.getElementById("hy"), { onClick: go, maxW: 74, gap: 5, bars: false });
  const unsub = onFleet((f) => {
    updateBadges();
    const yes = f.machines.filter((m) => m.paired);
    document.getElementById("nNot").textContent = f.waiting.length; document.getElementById("nYes").textContent = yes.length;
    hy.render(yes.map((m) => ({ key: m.name, name: m.name, st: m.state, label: "" })));
    const ag = { live: [], stale: [], offline: [], never: [] };
    f.machines.forEach((m) => ag[m.agent].push(m));
    document.getElementById("agents").innerHTML = Object.entries(ag).map(([k, ms]) => `<div class="ag ag-${k}"><div class="ag-h"><span class="dot"></span><b>${t("agent_" + k)}</b><b class="num">${ms.length}</b></div>
      <p>${t("agentWhy_" + k)}</p><div class="ag-pcs">${ms.slice(0, k === "live" ? 0 : 8).map((m) => `<a class="chip" href="${m.paired ? `#/fleet?pc=${m.name}&from=tests` : "#/tests"}">${m.name}${k === "offline" ? " · " + when(Date.now() / 1000 - m.last_seen_s) : k === "stale" ? " · " + m.last_seen_s + " s" : ""}</a>`).join("")}</div></div>`).join("");
    const fresh = yes.filter((m) => m.last_seen_s <= 10).length;
    const chk = (ok, a, b) => `<div class="kpi chk"><div class="ci ${ok ? "ok" : "warn"}">${ok ? "✓" : "!"}</div><div><b>${a}</b><span>${b}</span></div></div>`;
    document.getElementById("checks").innerHTML =
      chk(fresh === f.paired.length, t("chk1"), t("chk1s", { fresh, n: f.paired.length, off: f.off.length })) + chk(true, t("chk2"), t("chk2s")) +
      chk(true, t("chk3"), t("chk3s", { n: f.size, seed: f.seed }));
  });
  // the pairing queue: compare the code with the one on the PC's screen, then let it in or turn it away
  async function queue(r) {
    r = r || await api("/api/pairing");
    if (!r.ok) return;
    const q = r.data, el = document.getElementById("pq");
    if (!el) return;
    agentChecks(q.checks);
    pairWindow(q.window);
    const full = q.plan?.full ? `<div class="dnote plan-note" role="status"><b>${t(q.plan.edition === "free" ? "planFullFreeT" : "planFullT", { n: q.plan.max })}</b><p>${t(q.plan.edition === "free" ? "planFullFree" : "planFull", { n: q.plan.max })}</p></div>` : "";
    const card = (c, rejected) => `<div class="pqc ${rejected ? "rej" : ""}"><div class="pq1"><b>${c.pc}</b><span class="mini">${roomName(c.room)}, ${t("seat")} ${c.seat}</span><span class="mini r">${t("pqAsked", { at: when(c.asked_at) })}</span></div>
      <div class="pq2"><span>${c.model}</span><span>${c.ram_gb} GB RAM</span><span>${c.disk_kind}</span></div>
      ${rejected ? `<div class="pq3"><span class="mini">${t("pqRejected")}</span><button class="btn" data-pa="undo" data-pc="${c.pc}">${t("pqUndo")}</button></div>`
        : `<div class="pq3"><div><span class="mini">${t("pqCode")}</span><span class="code">${c.code}</span></div><button class="btn primary" data-pa="join" data-pc="${c.pc}">${t("pqJoin")}</button><button class="btn" data-pa="reject" data-pc="${c.pc}">${t("pqReject")}</button></div>`}</div>`;
    el.innerHTML = full + (q.waiting.length ? q.waiting.map((c) => card(c)).join("") : `<p class="empty">${t("pqEmpty")}</p>`) +
      q.rejected.map((c) => card(c, true)).join("") +
      (q.joined.length ? `<div class="pqj">${t("pqJoined", { list: q.joined.join(", ") })} ${q.joined.map((n) => `<button class="chip" data-pa="undo" data-pc="${n}">${t("pqUndoOne", { pc: n })}</button>`).join("")}
        <a class="chip" href="#/rooms">${t("pqToShelf")} →</a></div>` : "");
    el.querySelectorAll("[data-pa]").forEach((b) => (b.onclick = async () => {
      const x = await api("/api/pairing/" + b.dataset.pa, { pc: b.dataset.pc });
      if (x.ok) { queue(x); pollOnce(); }
      else if (x.data?.error === "plan_full") queue({ ok: true, data: x.data });   // the plan is full: say so, calmly
    }));
  }
  // Pairing window: a whole room joins on its own for some minutes instead of one click per PC.
  let pwTimer = null;
  function pairWindow(w) {
    const el = document.getElementById("pw");
    if (!el || !w) return;
    const ro = !!store.status?.acting;
    const rooms = Object.keys(w.waiting_by_room);
    const mm = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
    clearInterval(pwTimer);
    if (w.open) {
      const until = Date.now() + w.left_s * 1000;
      el.innerHTML = `<div class="pw-on"><div class="pw-h"><span class="pw-dot"></span><b>${t("pwOpen", { room: roomName(w.room) })}</b><span class="pw-left num" id="pwLeft">${mm(w.left_s)}</span></div>
        <div class="pw-bar"><i style="width:${Math.min(100, (w.joined.length / w.max) * 100)}%"></i></div>
        <p class="mini">${t("pwCount", { n: w.joined.length, max: w.max })}${w.subnet ? " · " + t("pwFrom", { net: w.subnet }) : ""}${w.joined.length ? " · " + w.joined.join(", ") : ""}</p>
        <p class="mini">${w.waiting_by_room[w.room] ? t("pwWaiting", { n: w.waiting_by_room[w.room] }) : t("pwNoneWaiting")}</p>
        ${ro ? "" : `<button class="btn sm" id="pwClose">${t("pwClose")}</button>`}</div>`;
      pwTimer = setInterval(() => {
        const left = Math.max(0, Math.round((until - Date.now()) / 1000)), x = document.getElementById("pwLeft");
        if (!x) return clearInterval(pwTimer);
        x.textContent = mm(left);
        if (left % 5 === 0) queue();                    // new arrivals show within a few seconds
      }, 1000);
      el.querySelector("#pwClose")?.addEventListener("click", async () => { const x = await api("/api/pairing/window_close", {}); if (x.ok) { queue(x); pollOnce(); } });
      return;
    }
    const last = w.last ? `<p class="mini pw-last">${t("pwLast", { room: roomName(w.last.room), n: w.last.joined.length, why: t("pwWhy_" + w.last.why) })}</p>` : "";
    el.innerHTML = `<details class="pw-box"${w.last ? "" : " open"}><summary>${t("pwTitle")}</summary>
      <p class="mini">${t("pwSub")}</p>${simNote("pairing")}
      <div class="pw-form"><label><span class="mini">${t("room")}</span><select id="pwRoom" ${ro ? "disabled" : ""}>${rooms.map((r) => `<option value="${r}">${roomName(r)}${w.waiting_by_room[r] ? ` (${t("pwWaitShort", { n: w.waiting_by_room[r] })})` : ""}</option>`).join("")}</select></label>
        <label><span class="mini">${t("pwFor")}</span><select id="pwMin" ${ro ? "disabled" : ""}>${w.minute_choices.map((m) => `<option value="${m}" ${m === 30 ? "selected" : ""}>${t("swMinutes", { n: m })}</option>`).join("")}</select></label>
        <label><span class="mini">${t("pwMax")}</span><input id="pwMax" type="number" min="1" max="${w.max_pcs}" value="24" ${ro ? "disabled" : ""}></label>
        <label><span class="mini">${t("pwNet")}</span><input id="pwNet" placeholder="10.0.12.0/24" ${ro ? "disabled" : ""}></label>
        ${ro ? "" : `<button class="btn primary" id="pwGo">${t("pwGo")}</button>`}</div>
      <p class="mini pw-err" id="pwErr" role="alert"></p>${last}</details>`;
    const go = el.querySelector("#pwGo");
    if (go) go.onclick = async () => {
      const x = await api("/api/pairing/window_open", { room: el.querySelector("#pwRoom").value, minutes: Number(el.querySelector("#pwMin").value),
        max: Number(el.querySelector("#pwMax").value), subnet: el.querySelector("#pwNet").value });
      if (x.ok) queue(x);
      else el.querySelector("#pwErr").textContent = t("pwErr_" + (x.data?.error || "x"));
    };
  }
  // a simulated switch failure: shows how the PCs behind one device become one problem
  async function switchCard(r) {
    r = r || await api("/api/rooms");
    const el = document.getElementById("swCard");
    if (!r.ok || !el) return;
    const rooms = r.data.rooms.map((x) => x.id), down = r.data.outages || {};
    const active = Object.entries(down);
    el.innerHTML = `<div class="card-h"><h2>${t("swTitle")}</h2><span class="sim-pill">${t("simulated")}</span></div>
      <div class="det"><p class="mini">${t("swSub")}</p>
      ${active.map(([room, w]) => `<div class="sw-on"><span class="pillst crit">${t("swDown", { dev: "SW-" + room.toUpperCase() })}</span><span class="mini">${roomName(room)} · ${t("swUntil", { at: when(w.end) })}</span>
        <a class="chip" href="#/problems">${t("problems")} →</a><button class="btn" data-sw-end="${room}">${t("swEnd")}</button></div>`).join("")}
      <div class="sw-form"><label class="mini" for="swRoom">${t("room")}</label><select id="swRoom">${rooms.map((x) => `<option value="${x}">${roomName(x)}</option>`).join("")}</select>
        <label class="mini" for="swMin">${t("swFor")}</label><select id="swMin">${[1, 2, 5].map((n) => `<option value="${n}" ${n === 2 ? "selected" : ""}>${t("swMinutes", { n })}</option>`).join("")}</select>
        <button class="btn primary" id="swGo">${t("swStart")}</button></div></div>`;
    document.getElementById("swGo").onclick = async () => {
      const x = await api("/api/sim/outage", { room: document.getElementById("swRoom").value, minutes: +document.getElementById("swMin").value });
      if (x.ok) { switchCard(x); pollOnce(); }
    };
    el.querySelectorAll("[data-sw-end]").forEach((b) => (b.onclick = async () => { const x = await api("/api/sim/outage_end", { room: b.dataset.swEnd }); if (x.ok) { switchCard(x); pollOnce(); } }));
  }
  queue();
  if (store.status?.demo !== false) switchCard();
  startPolling();
  return () => { unsub(); hy.destroy(); clearInterval(pwTimer); };
}

export function settingsView(params = new URLSearchParams()) {
  const content = shell("app", t("appSettings"), t("setTitle"));
  const lic = store.status.licence;
  content.innerHTML = `
  <div class="settings">
    <div class="card set"><div class="set-row"><div><b>${t("language")}</b></div>
      <div class="lang big"><span data-l="en" class="${lang() === "en" ? "on" : ""}">English</span><span data-l="pl" class="${lang() === "pl" ? "on" : ""}">Polski</span></div></div>
      <div class="set-row"><div><b>${t("welcomeAgain")}</b><span>${t("welcomeAgainSub")}</span></div><button class="btn" id="openW">${t("openWelcome")}</button></div>
      <div class="set-row"><div><b>${t("setIntros")}</b><span>${t("setIntrosSub")}</span></div><label class="sw"><input type="checkbox" id="introsOn" ${introsOn() ? "checked" : ""}> ${t("setIntrosOn")}</label></div>
      <div class="set-row"><div><b>${t("supSettings")}</b><span>${t("supSettingsSub")}</span></div><a class="btn" href="#/support">${t("supSettings")} →</a></div></div>
    <div class="card set" id="bkCard"><div class="card-h"><h2>${t("bkTitle")}</h2></div><p class="mini pad">${t("bkSub")}</p><div class="bk" id="bkBox"></div></div>
    ${store.status.dev_tools ? `<div class="card set dev"><div class="card-h"><h2>${t("dev")}</h2><span class="sim-pill">${t("simulated")}</span></div><p class="mini pad">${t("devSub")}</p>
      <div class="set-row"><div><b>${t("simLicence")}</b></div><div class="ctl">
        <select id="sl">${["none", "active", "grace", "expired"].map((s) => `<option ${lic.status === s ? "selected" : ""} value="${s}">${s.toUpperCase()}</option>`).join("")}</select>
        <select id="se" aria-label="${t("acEdition")}">${["paid", "free"].map((e) => `<option ${(lic.edition || "paid") === e ? "selected" : ""} value="${e}">${t("ed_" + e)}</option>`).join("")}</select>
        <label class="mini">${t("graceLeft")} <input id="gd" type="number" min="1" max="21" value="${lic.grace_days_left ?? 14}"></label>
        <button class="btn" id="applyL">${t("apply")}</button></div></div>
      <div class="set-row"><div><b>${t("fleetSize")}</b></div><div class="ctl">${store.status.sizes.map((n) => `<span class="chip ${store.status.fleet.size === n ? "on" : ""}" data-n="${n}">${n} ${t("pcs")}</span>`).join("")}</div></div>
    </div>` : ""}
  </div>`;
  content.querySelectorAll("[data-l]").forEach((el) => { el.onclick = () => { setLang(el.dataset.l); settingsView(); }; keyClick(el); el.setAttribute("aria-pressed", String(el.classList.contains("on"))); });
  document.getElementById("openW").onclick = openWelcome;
  document.getElementById("introsOn").onchange = (e) => { setIntros(e.target.checked); fillIntro(); };
  if (!store.status.acting) mountBackup(document.getElementById("bkBox"), "settings").then(() => { if (params.get("scroll") === "bkCard") document.getElementById("bkCard")?.scrollIntoView({ block: "center" }); });
  else document.getElementById("bkBox").innerHTML = `<p class="mini pad">${t("bkViewer")}</p>`;
  // the developer card exists only in the prototype and the public demo (store.status.dev_tools), never in a real build
  const applyL = document.getElementById("applyL");
  if (applyL) applyL.onclick = async () => {
    await api("/api/licence/simulate", { status: document.getElementById("sl").value, grace_days_left: +document.getElementById("gd").value || 14, edition: document.getElementById("se").value });
    store.fleet = null;
    await refreshStatus();
    if (store.status.licence.server_live && store.status.signed_in) settingsView();
    else window.dispatchEvent(new Event("pcwc:locked"));
  };
  content.querySelectorAll("[data-n]").forEach((el) => keyClick(el));
  content.querySelectorAll("[data-n]").forEach((el) => (el.onclick = async () => {
    await api("/api/fleet/size", { size: +el.dataset.n }); resetHistory(); store.fleet = null; store.dashboards = null; await refreshStatus(); settingsView();
  }));
  return null;
}

const PLANNED = { problems: ["problems", "alert"], dashboards: ["dashboards", "grid"], rooms: ["rooms", "seats"],
  support: ["support", "star"] };
const ACTIVE = { problems: "problems", reports: "reports", dashboards: "dash", rooms: "rooms", support: "" };

export function plannedView(name) {
  const [key, icon] = PLANNED[name] || ["nfPage", "doc"];
  const content = shell(ACTIVE[name] ?? "", t("nfPage"), t(key));
  const b = backTarget();
  content.innerHTML = `<div class="card planned"><div class="pi">${I[icon] || ""}</div><h2>${t(key)}</h2>
    <p>${t("plannedText")}</p>
    <div class="planned-go"><span class="mini">${t("plannedGo")}</span>
      <button class="btn primary" id="pBack">← ${t("back")} ${t("backTo", { x: b.label })}</button>
      <a class="btn" href="#/dashboard">${t("overview")}</a><a class="btn" href="#/deepmonitor">DeepMonitor</a><a class="btn" href="#/fleet">${t("fleetCenter")}</a></div></div>`;
  document.getElementById("pBack").onclick = () => b.run();
  const unsub = onFleet(() => updateBadges()); startPolling();
  return unsub;
}

// A page a Viewer (simulated sign-in as a teacher) does not open: why, and the way back.
export function viewerBlockedView(name) {
  const a = store.status.acting;
  const content = shell("", t("vbBlockedT"), t(nav.routes[name]?.label || "planned"));
  content.innerHTML = `<div class="card planned"><div class="pi">${I.user}</div><h2>${t("vbBlockedT")}</h2>
    <p>${t("vbBlockedText", { name: a.name })}</p>
    <div class="planned-go"><a class="btn primary" href="#/dashboard">${t("overview")}</a><a class="btn" href="#/fleet">${t("fleetCenter")}</a>
      <button class="btn" id="vbBack2">${t("vbBack")}</button></div></div>`;
  document.getElementById("vbBack2").onclick = () => actAs("admin");
  const unsub = onFleet(() => updateBadges()); startPolling();
  return unsub;
}
