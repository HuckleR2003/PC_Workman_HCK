// Your account: the local admin (password, Windows Hello planned), users with roles,
// the session log and the licence (status, days, PCs in the plan, the next online check).
import { roomName, t } from "../i18n.js";
import { api, onFleet, refreshStatus, startPolling, store } from "../store.js";
import { actAs, esc, shell, toast, updateBadges } from "../shell.js";
import { when } from "../when.js";
import { licenceCheckHtml, loadLicenceCheck, wireLicenceCheck } from "../licencecheck.js";
import { help } from "../help.js";
import { lockNow } from "./lock.js";
import { simBadge } from "../simbadge.js";

// A teacher or room caretaker: their own account only (who they are, Lock now, their two-step sign-in).
function ownAccount(content, d) {
  const me = d.me;
  content.innerHTML = `<div class="ac"><section class="card ac-sec"><div class="cf-h"><h2>${t("acMine")}</h2><p>${t("acMineSub")}</p></div>
      <dl class="ac-lic"><dt>${t("acName")}</dt><dd><b>${esc(me.name)}</b></dd><dt>${t("acRole")}</dt><dd><span class="role r-${me.role}">${t("acRole_" + me.role)}</span></dd>
        <dt>${t("acRooms")}</dt><dd>${me.rooms.map((x) => esc(roomName(x))).join(", ")}</dd></dl>
      <p class="mini">${t("acMinePw")}</p>
      <div class="sl-row"><button class="btn sm" id="slNow">🔒 ${t(d.own ? "acMineOut" : "slNow")}</button></div></section>
    <section class="card ac-sec" id="tsSec"><div class="cf-h"><h2>${t("tsTitle")} ${help("twostep")}</h2><p>${t("tsSubMine")}</p></div><div id="tsBox"></div></section></div>`;
  content.querySelector("#slNow").onclick = () => lockNow();
  drawTwoStepIn(document.getElementById("tsBox"));
  return null;
}

// Two-step sign-in (TOTP) of the account that is signed in: on with one code from the app, 8 recovery codes shown once.
async function drawTwoStepIn(box, start, codes, msg) {
  if (!box) return;
  const st = (await refreshStatus())?.twostep || {};
  const demo = st.demo_code ? `<p class="ts-demo mini">${t("tsDemoCode")} <code>${st.demo_code}</code> <span class="ro-chip">${t("simulated")}</span></p>` : "";
  const codeForm = (id, label) => `<form class="pr-row" id="${id}"><input inputmode="numeric" autocomplete="one-time-code" maxlength="11" placeholder="123456" aria-label="${t("tsCodeL")}"><button class="btn sm primary" type="submit">${label}</button></form>`;
  if (codes) {
    box.innerHTML = `<div class="ts-rec"><b>${t("tsRecT")}</b><p class="mini">${t("tsRec")}</p><div class="ts-codes">${codes.map((c) => `<code>${c}</code>`).join("")}</div>
      <button class="btn sm" id="tsCopy">${t("ofCopy")}</button> <button class="btn sm primary" id="tsDone">${t("tsSaved")}</button></div>`;
    box.querySelector("#tsCopy").onclick = () => navigator.clipboard?.writeText(codes.join("\n")).catch(() => {});
    box.querySelector("#tsDone").onclick = () => drawTwoStepIn(box);
    return;
  }
  if (st.enabled) {
    box.innerHTML = `<p><span class="pillst ok">${t("tsOn")}</span> <span class="mini">${t("tsOnSince", { when: when(st.enabled_at) })} · ${t("tsLeft", { n: st.recovery_left })}</span></p>
      <p class="mini">${t("tsOnHow")}</p>${demo}<p class="mini">${t("tsOffL")}</p>${codeForm("tsOff", t("tsOffBtn"))}<p class="cf-err" id="tsMsg">${msg || ""}</p>`;
    box.querySelector("#tsOff").onsubmit = async (e) => {
      e.preventDefault();
      const r = await api("/api/account/2fa/disable", { code: e.target.querySelector("input").value });
      if (r.ok) drawTwoStepIn(box, null, null); else box.querySelector("#tsMsg").textContent = t("tsErr_" + r.data.error);
    };
    return;
  }
  if (start) {
    box.innerHTML = `<ol class="ts-steps"><li>${t("tsS1")}</li><li>${t("tsS2")}<div class="of-code"><code id="tsKey">${start.secret.match(/.{1,4}/g).join(" ")}</code><button class="btn sm" id="tsCopyKey" type="button">${t("ofCopy")}</button></div>
        <details class="mini"><summary>${t("tsUri")}</summary><code class="ts-uri">${esc(start.uri)}</code></details></li>
      <li>${t("tsS3")}${demo}${codeForm("tsConfirm", t("tsConfirm"))}</li></ol><p class="cf-err" id="tsMsg"></p>`;
    box.querySelector("#tsCopyKey").onclick = () => navigator.clipboard?.writeText(start.secret).catch(() => {});
    box.querySelector("#tsConfirm").onsubmit = async (e) => {
      e.preventDefault();
      const r = await api("/api/account/2fa/confirm", { code: e.target.querySelector("input").value });
      if (r.ok) drawTwoStepIn(box, null, r.data.recovery); else box.querySelector("#tsMsg").textContent = t("tsErr_" + r.data.error);
    };
    return;
  }
  box.innerHTML = `<p><span class="pillst grey">${t("tsOff")}</span></p><p class="mini">${t("tsWhy")}</p><button class="btn sm primary" id="tsStart">${t("tsStart")}</button><p class="cf-err">${msg || ""}</p>`;
  box.querySelector("#tsStart").onclick = async () => {
    const r = await api("/api/account/2fa/start", {});
    if (r.ok) drawTwoStepIn(box, r.data); else drawTwoStepIn(box, null, null, t("tsErr_" + r.data.error));
  };
}

export async function accountView() {
  const content = shell("account", t("navApp"), t("account"));
  let r = await api("/api/account");
  if (!r.ok) return null;
  let d = r.data;
  let editing = null;      // user id being edited, "new", or null
  if (d.limited) return ownAccount(content, d);

  function draw() {
    const lic = d.licence;
    const users = d.users.map((u) => `<tr><td><b>${esc(u.name)}</b>${u.builtin ? ` <span class="mini">${t("acBuiltin")}</span>` : ""}</td>
      <td><span class="role r-${u.role}">${t("acRole_" + u.role)}</span></td><td>${u.role === "admin" ? t("acAllRooms") : u.rooms.map((x) => esc(roomName(x))).join(", ")}</td>
      <td class="r">${u.has_password ? `<span class="mini ac-haspw">${t("acUHasPw")}</span> ` : ""}${u.twostep ? `<span class="mini ac-haspw">${t("acUHas2fa")}</span> <button class="btn sm" data-tsoff="${u.id}" data-name="${esc(u.name)}" title="${t("acU2faOffT")}">${t("acU2faOff")}</button> ` : ""}${u.role !== "admin" && u.rooms.length ? `<button class="btn sm" data-as="${u.id}" title="${t("acViewAsT")}">${t("acViewAs")}</button> ` : ""}${u.builtin ? "" : `<button class="btn sm" data-edit="${u.id}">${t("acEditUser")}</button> <button class="btn sm" data-del="${u.id}" data-name="${esc(u.name)}">${t("acDelete")}</button>`}</td></tr>`).join("");
    const cur = editing && editing !== "new" ? d.users.find((u) => u.id === editing) : null;
    const form = editing ? `<div class="ac-form" id="acForm"><div class="ac-f"><label for="acUName">${t("acName")}</label><input id="acUName" maxlength="32" value="${esc(cur?.name || "")}" autocomplete="off"></div>
      <div class="ac-f"><label for="acURole">${t("acRole")}</label><select id="acURole">${d.roles.map((x) => `<option value="${x}" ${(cur?.role || "viewer") === x ? "selected" : ""}>${t("acRole_" + x)}</option>`).join("")}</select></div>
      <div class="ac-f" id="acURoomsBox"><span class="lbl">${t("acRooms")}</span><div class="ac-rooms">${d.rooms.map((x) => `<label><input type="checkbox" value="${x}" ${cur?.rooms?.includes(x) ? "checked" : ""}> ${esc(roomName(x))}</label>`).join("")}</div></div>
      ${cur ? `<div class="ac-f ac-upw"><span class="lbl">${t("acUPw")}</span><div class="ac-upw-in"><input type="text" name="username" value="${esc(cur.name)}" autocomplete="username" hidden>
        <input type="password" id="acUPw1" autocomplete="new-password" minlength="${d.min_password}" aria-label="${t("acNew")}" placeholder="${t("acNew")}">
        <input type="password" id="acUPw2" autocomplete="new-password" aria-label="${t("acRep")}" placeholder="${t("acRep")}">
        <button class="btn sm" id="acUPwSet" type="button">${t("acUPwSet")}</button></div>
        <p class="mini">${t(d.demo ? "acUPwDemo" : "acUPwHow", { name: esc(cur.name), n: d.min_password })}</p><span class="cf-msg" id="acUPwMsg" role="status"></span></div>` : ""}
      <div class="ac-f btns"><button class="btn sm primary" id="acUSave">${t("acSaveUser")}</button><button class="btn sm" id="acUCancel">${t("acCancel")}</button><span class="cf-err" id="acUErr" role="alert"></span></div></div>` : "";
    const ev = (s) => `<tr class="${s.event === "failed" ? "bad" : ""}"><td>${when(s.at)}</td><td>${esc(s.user)}</td><td>${t("acEv_" + s.event)}</td><td>${t("acWhere_" + s.where).startsWith("acWhere_") ? esc(s.where) : t("acWhere_" + s.where)}${s.simulated ? ` <span class="sim-pill">${t("acSimRow")}</span>` : ""}</td></tr>`;
    content.innerHTML = `<div class="ac">
      <div class="ac-grid">
        <section class="card ac-sec"><div class="cf-h"><h2>${t("acAdmin")}</h2><p>${d.password_set ? t("acPwdSet", { when: when(d.password_changed_at) }) : t("acPwdNone")}</p></div>
          <form class="ac-pwd" id="acPwd" autocomplete="off"><h3>${t("acPwd")}</h3>
            <input type="text" name="username" value="admin" autocomplete="username" hidden>
            ${d.password_set ? `<label>${t("acCur")}<input type="password" id="pCur" autocomplete="current-password"></label>` : ""}
            <label>${t("acNew")}<input type="password" id="pNew" autocomplete="new-password" minlength="${d.min_password}"></label>
            <label>${t("acRep")}<input type="password" id="pRep" autocomplete="new-password"></label>
            <p class="mini">${t("acPwdRule", { n: d.min_password })}</p>${d.demo ? `<p class="mini nw-rule">${t("acPwdDemo")}</p>` : ""}
            <div class="cf-foot"><button class="btn sm primary" type="submit">${t("acPwdBtn")}</button><span class="cf-msg" id="pMsg" role="status"></span></div></form>
          <div class="ac-hello"><div><b>${t("acHello")}</b><span class="mini">${t("acHelloSub")}</span></div><div class="ac-hello-a">${simBadge("hello", { compact: true })}<a class="btn sm" href="#/guides?g=hello">${t("gdOpen")}</a></div></div></section>
        <section class="card ac-sec"><div class="cf-h"><h2>${t("acLicence")}</h2><p>${t("acLicNote")}</p></div>
          <dl class="ac-lic"><dt>${t("acStatus")}</dt><dd><span class="lic-dot s-${lic.status}"></span>${t("licSt_" + lic.status)}</dd>
            ${lic.organisation ? `<dt>${t("acOrg")}</dt><dd>${esc(lic.organisation)}</dd>` : ""}
            ${lic.days_to_end != null ? `<dt>${t("acDaysLeft")}</dt><dd>${lic.days_to_end}</dd>` : ""}
            ${lic.grace_days_left != null ? `<dt>${t("acDaysLeft")}</dt><dd>${lic.grace_days_left}</dd>` : ""}
            ${lic.edition ? `<dt>${t("acEdition")}</dt><dd><b>${t("ed_" + lic.edition)}</b><span class="mini ac-ed">${t("ed_" + lic.edition + "_s")}</span></dd>` : ""}
            ${lic.max_pcs ? `<dt>${t("acPcs")}</dt><dd><div class="ac-bar"><i style="width:${Math.min(100, Math.round(100 * d.paired / lic.max_pcs))}%"></i></div>${d.paired} / ${lic.max_pcs}</dd>` : ""}
            <dt>${t("acNextCheck")}</dt><dd><a href="#lcSec">${t("acSeeCheck")} ↓</a></dd></dl>
          ${lic.simulated ? `<p class="mini">${t("acLicSim")} <a href="#/settings">${t("appSettings")} →</a></p>` : ""}</section>
      </div>
      <section class="card ac-sec" id="slSec"><div class="cf-h"><h2>${t("slTitle")}</h2><p>${t("slSub")}</p></div><div id="slBox"></div></section>
      <section class="card ac-sec" id="tsSec"><div class="cf-h"><h2>${t("tsTitle")} ${help("twostep")}</h2><p>${t("tsSub")}</p></div><div id="tsBox"></div></section>
      <section class="card ac-sec" id="lcSec"><div class="cf-h"><h2>${t("lcTitle")} ${help("lcheck")}</h2><p>${t("lcSub")}</p></div><div id="lcBox"></div></section>
      <section class="card ac-sec"><div class="cf-h ac-uh"><div><h2>${t("acUsers")}</h2><p>${t("acUsersSub")}</p></div>${editing ? "" : `<button class="btn sm primary" id="acAdd">+ ${t("acAddUser")}</button>`}</div>
        ${form}<table class="tbl ac-users"><thead><tr><th>${t("acName")}</th><th>${t("acRole")}</th><th>${t("acRooms")}</th><th></th></tr></thead><tbody>${users}</tbody></table>
        <div class="cf-err" id="acDelErr" role="alert"></div></section>
      <section class="card ac-sec"><div class="cf-h"><h2>${t("acSessions")}</h2></div>
        <table class="tbl ac-ses"><thead><tr><th>${t("acWhen")}</th><th>${t("acWho")}</th><th>${t("acWhat")}</th><th>${t("acWhere")}</th></tr></thead><tbody>${d.sessions.map(ev).join("")}</tbody></table></section></div>`;
    wire();
    drawFirstWeek();
    drawCheck();
    drawTwoStep();
    drawScreenLock();
  }

  // Screen lock: minutes without activity before Central locks, Lock now, and the wall display.
  function drawScreenLock() {
    const box = document.getElementById("slBox");
    if (!box) return;
    const sc = store.status.screen, ro = !!store.status.acting;
    const mm = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
    box.innerHTML = `<div class="sl-row"><label class="sl-f"><span>${t("slIdle")}</span><select id="slIdle" ${ro ? "disabled" : ""}>${sc.choices.map((m) =>
        `<option value="${m}" ${m === sc.idle_min ? "selected" : ""}>${m ? t("slMin", { n: m }) : t("slOff")}</option>`).join("")}</select></label>
      <label class="sl-chk"><input type="checkbox" id="slNames" ${sc.wall.names ? "checked" : ""} ${ro ? "disabled" : ""}> ${t("slNames")}</label>
      ${ro ? "" : `<button class="btn sm primary" id="slSave">${t("slSave")}</button>`}</div>
      <p class="mini" id="slLeft">${!sc.idle_min ? t("slOffWhy") : sc.idle_enforced ? t("slLeft", { t: mm(sc.idle_left_s ?? sc.idle_min * 60) }) : t("slDevOff")}</p>
      <div class="sl-row"><button class="btn sm" id="slNow">🔒 ${t("slNow")} <kbd>Ctrl Shift L</kbd></button>
        <button class="btn sm" id="slWall">${t("lkWall")}</button><span class="mini">${t("slWallWhy")}</span></div>
      <p class="mini sl-msg" id="slMsg" role="status"></p>`;
    box.querySelector("#slNow").onclick = () => lockNow();
    box.querySelector("#slWall").onclick = () => lockNow("wall");
    const save = box.querySelector("#slSave");
    if (save) save.onclick = async () => {
      const r = await api("/api/screen/idle", { minutes: Number(box.querySelector("#slIdle").value), wall_names: box.querySelector("#slNames").checked });
      if (r.ok) { store.status.screen = r.data.screen; drawScreenLock(); document.getElementById("slMsg").textContent = t("saved"); }
      else document.getElementById("slMsg").textContent = t("lpErr_x");
    };
  }

  const drawTwoStep = (start, codes, msg) => drawTwoStepIn(document.getElementById("tsBox"), start, codes, msg);

  async function drawCheck(p, msg) {
    p = p || await loadLicenceCheck();
    const box = document.getElementById("lcBox");
    if (!box || !p) return;
    box.innerHTML = licenceCheckHtml(p);
    wireLicenceCheck(box, { onChange: (np, m) => drawCheck(np, m) });
    if (msg) box.querySelector("#lcMsg").textContent = msg;
    const to = (location.hash.match(/[?&]scroll=(lcSec|tsSec)\b/) || [])[1];
    if (to) setTimeout(() => document.getElementById(to)?.scrollIntoView(), 700);
  }

  async function drawFirstWeek() {               // the First week card, hidden on the overview, comes back from here
    if (store.status?.acting) return;
    const r = await api("/api/first_week");
    const box = content.querySelector(".ac-hello");
    if (!r.ok || !r.data.hidden || !box || document.getElementById("acFw")) return;
    box.insertAdjacentHTML("afterend", `<p class="mini ac-fw" id="acFw">${t("fwHidden")} <button class="btn sm" id="acFwShow">${t("fwShow")}</button></p>`);
    document.getElementById("acFwShow").onclick = async () => { if ((await api("/api/first_week/show", {})).ok) location.hash = "#/dashboard"; };
  }

  function wire() {
    const q = (s) => document.getElementById(s);
    q("acPwd").onsubmit = async (e) => {
      e.preventDefault();
      const x = await api("/api/account/password", { current: q("pCur")?.value || "", new: q("pNew").value, repeat: q("pRep").value });
      if (x.ok) { d = x.data; draw(); q("pMsg").textContent = t("acPwdOk"); q("pMsg").className = "cf-msg ok"; }
      else { q("pMsg").textContent = t("acErr_" + x.data.error, { n: d.min_password }); q("pMsg").className = "cf-msg bad"; }
    };
    q("acAdd")?.addEventListener("click", () => { editing = "new"; draw(); q("acUName").focus(); });
    content.querySelectorAll("[data-edit]").forEach((b) => (b.onclick = () => { editing = b.dataset.edit; draw(); }));
    content.querySelectorAll("[data-as]").forEach((b) => (b.onclick = () => actAs(b.dataset.as)));
    q("acUPwSet")?.addEventListener("click", async () => {
      const x = await api("/api/account/user_password", { id: editing, new: q("acUPw1").value, repeat: q("acUPw2").value });
      const m = q("acUPwMsg");
      if (x.ok) { d = x.data; q("acUPw1").value = q("acUPw2").value = ""; m.textContent = t("acUPwOk"); m.className = "cf-msg ok"; }
      else { m.textContent = t("acErr_" + x.data.error, { n: d.min_password }); m.className = "cf-msg bad"; }
    });
    content.querySelectorAll("[data-tsoff]").forEach((b) => (b.onclick = () => {
      const cell = b.parentElement;
      cell.innerHTML = `<span class="mini">${t("acU2faOffAsk", { name: b.dataset.name })}</span> <button class="btn sm danger" data-yes>${t("acU2faOff")}</button> <button class="btn sm" data-no>${t("acCancel")}</button>`;
      cell.querySelector("[data-no]").onclick = draw;
      cell.querySelector("[data-yes]").onclick = async () => {
        const x = await api("/api/account/user_2fa_off", { id: b.dataset.tsoff });
        if (x.ok) { d = x.data; draw(); toast(t("acU2faOffDone", { name: b.dataset.name })); } else q("acDelErr").textContent = t("acErr_" + x.data.error);
      };
    }));
    content.querySelectorAll("[data-del]").forEach((b) => (b.onclick = () => {
      const cell = b.parentElement;
      cell.innerHTML = `<span class="mini">${t("acDelAsk", { name: b.dataset.name })}</span> <button class="btn sm danger" data-yes>${t("acDelete")}</button> <button class="btn sm" data-no>${t("acCancel")}</button>`;
      cell.querySelector("[data-no]").onclick = draw;
      cell.querySelector("[data-yes]").onclick = async () => {
        const x = await api("/api/account/user_delete", { id: b.dataset.del });
        if (x.ok) { d = x.data; draw(); } else q("acDelErr").textContent = t("acErr_" + x.data.error);
      };
    }));
    if (!q("acForm")) return;
    const role = q("acURole");
    const rooms = () => { q("acURoomsBox").hidden = role.value === "admin"; };
    role.onchange = rooms; rooms();
    q("acUCancel").onclick = () => { editing = null; draw(); };
    q("acUSave").onclick = async () => {
      const body = { name: q("acUName").value, role: role.value, rooms: [...content.querySelectorAll(".ac-rooms input:checked")].map((i) => i.value) };
      if (editing !== "new") body.id = editing;
      const x = await api("/api/account/user_save", body);
      if (x.ok) { d = x.data; editing = null; draw(); } else q("acUErr").textContent = t("acErr_" + x.data.error);
    };
  }

  draw();
  const unsub = onFleet(() => updateBadges());
  startPolling();
  return unsub;
}
