// Your account: the local admin (password, Windows Hello planned), users with roles,
// the session log and the licence (status, days, PCs in the plan, the next online check).
import { roomName, t } from "../i18n.js";
import { api, onFleet, startPolling, store } from "../store.js";
import { actAs, esc, shell, updateBadges } from "../shell.js";
import { when } from "../when.js";
import { licenceCheckHtml, loadLicenceCheck, wireLicenceCheck } from "../licencecheck.js";
import { help } from "../help.js";

export async function accountView() {
  const content = shell("account", t("navApp"), t("account"));
  let r = await api("/api/account");
  if (!r.ok) return null;
  let d = r.data;
  let editing = null;      // user id being edited, "new", or null

  function draw() {
    const lic = d.licence;
    const users = d.users.map((u) => `<tr><td><b>${esc(u.name)}</b>${u.builtin ? ` <span class="mini">${t("acBuiltin")}</span>` : ""}</td>
      <td><span class="role r-${u.role}">${t("acRole_" + u.role)}</span></td><td>${u.role === "admin" ? t("acAllRooms") : u.rooms.map((x) => esc(roomName(x))).join(", ")}</td>
      <td class="r">${u.role === "viewer" && u.rooms.length ? `<button class="btn sm" data-as="${u.id}" title="${t("acViewAsT")}">${t("acViewAs")}</button> ` : ""}${u.builtin ? "" : `<button class="btn sm" data-edit="${u.id}">${t("acEditUser")}</button> <button class="btn sm" data-del="${u.id}" data-name="${esc(u.name)}">${t("acDelete")}</button>`}</td></tr>`).join("");
    const cur = editing && editing !== "new" ? d.users.find((u) => u.id === editing) : null;
    const form = editing ? `<div class="ac-form" id="acForm"><div class="ac-f"><label for="acUName">${t("acName")}</label><input id="acUName" maxlength="32" value="${esc(cur?.name || "")}" autocomplete="off"></div>
      <div class="ac-f"><label for="acURole">${t("acRole")}</label><select id="acURole">${d.roles.map((x) => `<option value="${x}" ${(cur?.role || "viewer") === x ? "selected" : ""}>${t("acRole_" + x)}</option>`).join("")}</select></div>
      <div class="ac-f" id="acURoomsBox"><span class="lbl">${t("acRooms")}</span><div class="ac-rooms">${d.rooms.map((x) => `<label><input type="checkbox" value="${x}" ${cur?.rooms?.includes(x) ? "checked" : ""}> ${esc(roomName(x))}</label>`).join("")}</div></div>
      <div class="ac-f btns"><button class="btn sm primary" id="acUSave">${t("acSaveUser")}</button><button class="btn sm" id="acUCancel">${t("acCancel")}</button><span class="cf-err" id="acUErr" role="alert"></span></div></div>` : "";
    const ev = (s) => `<tr class="${s.event === "failed" ? "bad" : ""}"><td>${when(s.at)}</td><td>${esc(s.user)}</td><td>${t("acEv_" + s.event)}</td><td>${t("acWhere_" + s.where) || esc(s.where)}${s.simulated ? ` <span class="sim-pill">${t("acSimRow")}</span>` : ""}</td></tr>`;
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
          <div class="ac-hello"><div><b>${t("acHello")}</b><span class="mini">${t("acHelloSub")}</span></div><label class="tgl off"><input type="checkbox" disabled><span></span></label></div></section>
        <section class="card ac-sec"><div class="cf-h"><h2>${t("acLicence")}</h2><p>${t("acLicNote")}</p></div>
          <dl class="ac-lic"><dt>${t("acStatus")}</dt><dd><span class="lic-dot s-${lic.status}"></span>${t("licSt_" + lic.status)}</dd>
            ${lic.organisation ? `<dt>${t("acOrg")}</dt><dd>${esc(lic.organisation)}</dd>` : ""}
            ${lic.days_to_end != null ? `<dt>${t("acDaysLeft")}</dt><dd>${lic.days_to_end}</dd>` : ""}
            ${lic.grace_days_left != null ? `<dt>${t("acDaysLeft")}</dt><dd>${lic.grace_days_left}</dd>` : ""}
            ${lic.max_pcs ? `<dt>${t("acPcs")}</dt><dd><div class="ac-bar"><i style="width:${Math.min(100, Math.round(100 * d.paired / lic.max_pcs))}%"></i></div>${d.paired} / ${lic.max_pcs}</dd>` : ""}
            <dt>${t("acNextCheck")}</dt><dd><a href="#lcSec">${t("acSeeCheck")} ↓</a></dd></dl>
          ${lic.simulated ? `<p class="mini">${t("acLicSim")} <a href="#/settings">${t("appSettings")} →</a></p>` : ""}</section>
      </div>
      <section class="card ac-sec" id="lcSec"><div class="cf-h"><h2>${t("lcTitle")} ${help("lcheck")}</h2><p>${t("lcSub")}</p></div><div id="lcBox"></div></section>
      <section class="card ac-sec"><div class="cf-h ac-uh"><div><h2>${t("acUsers")}</h2><p>${t("acUsersSub")}</p></div>${editing ? "" : `<button class="btn sm primary" id="acAdd">+ ${t("acAddUser")}</button>`}</div>
        ${form}<table class="tbl ac-users"><thead><tr><th>${t("acName")}</th><th>${t("acRole")}</th><th>${t("acRooms")}</th><th></th></tr></thead><tbody>${users}</tbody></table>
        <div class="cf-err" id="acDelErr" role="alert"></div></section>
      <section class="card ac-sec"><div class="cf-h"><h2>${t("acSessions")}</h2></div>
        <table class="tbl ac-ses"><thead><tr><th>${t("acWhen")}</th><th>${t("acWho")}</th><th>${t("acWhat")}</th><th>${t("acWhere")}</th></tr></thead><tbody>${d.sessions.map(ev).join("")}</tbody></table></section></div>`;
    wire();
    drawCheck();
  }

  async function drawCheck(p, msg) {
    p = p || await loadLicenceCheck();
    const box = document.getElementById("lcBox");
    if (!box || !p) return;
    box.innerHTML = licenceCheckHtml(p);
    wireLicenceCheck(box, { onChange: (np, m) => drawCheck(np, m) });
    if (msg) box.querySelector("#lcMsg").textContent = msg;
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
