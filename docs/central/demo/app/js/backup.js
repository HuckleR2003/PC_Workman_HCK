// Backup and restore: one file protected with a password. Made in App settings; restored there or, on a
// new PC, from the welcome window before the licence. Nothing leaves the PC: the file is saved by the
// browser where the admin chooses (a USB stick, a share).
import { t } from "./i18n.js";
import { api } from "./store.js";
import { esc } from "./shell.js";
import { when } from "./when.js";

const kb = (n) => (n >= 1024 * 1024 ? (n / 1024 / 1024).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB");
const day = (s) => new Date(s * 1000).toLocaleString(document.documentElement.lang || "en", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });

function summaryHtml(s) {
  const rows = [[t("bkPlace"), s.place || "·"], [t("bkRooms"), s.rooms], [t("bkStations"), s.stations], [t("bkDash"), s.dashboards],
    [t("bkUsers"), s.users], [t("bkExc"), s.exceptions], [t("bkLessons"), s.lessons],
    [t("bkAdminPass"), s.admin_password ? t("bkYes") : t("bkNo")], [t("bkTwoStep"), s.twostep ? t("bkYes") : t("bkNo")]];
  return `<dl class="bk-sum">${rows.map(([a, b]) => `<dt>${a}</dt><dd>${esc(String(b))}</dd>`).join("")}</dl>`;
}

// mode "settings": make and restore; mode "welcome": restore only (a new PC)
export async function mountBackup(el, mode = "settings") {
  if (!el) return;
  const info = (await api("/api/backup")).data || {};
  const make = mode === "settings";
  el.innerHTML = `${make ? `<div class="bk-part"><h3>${t("bkMake")}</h3>
      <p class="mini ${info.last ? "" : "bk-never"}">${info.last ? t("bkLast", { when: when(info.last), size: kb(info.size || 0) }) : t("bkNever")}</p>
      <div class="bk-row"><input type="password" id="bkP1" placeholder="${t("bkPass")}" aria-label="${t("bkPass")}" autocomplete="new-password">
        <input type="password" id="bkP2" placeholder="${t("bkPass2")}" aria-label="${t("bkPass2")}" autocomplete="new-password">
        <button class="btn primary" id="bkGo">${t("bkGo")}</button></div>
      <p class="mini">${t("bkWhat", { n: info.min_password || 8 })}</p><p class="mini bk-msg" id="bkMsg" role="status"></p></div>` : ""}
    <div class="bk-part"><h3>${t(make ? "bkRestore" : "bkRestoreNew")}</h3>
      <p class="mini">${t(make ? "bkRestoreSub" : "bkRestoreNewSub")}</p>
      <div class="bk-row"><input type="file" id="bkFile" accept=".pcwc-backup,.txt" aria-label="${t("bkFile")}">
        <input type="password" id="bkRP" placeholder="${t("bkPass")}" aria-label="${t("bkPass")}" autocomplete="off">
        <button class="btn" id="bkCheck">${t("bkCheck")}</button></div>
      <div id="bkFound"></div><p class="mini bk-msg" id="bkRMsg" role="status"></p></div>`;
  const msg = (id, text, ok = true) => { const m = el.querySelector(id); m.textContent = text; m.classList.toggle("bad", !ok); };
  if (make) el.querySelector("#bkGo").onclick = async () => {
    const r = await api("/api/backup/create", { password: el.querySelector("#bkP1").value, repeat: el.querySelector("#bkP2").value });
    if (!r.ok) return msg("#bkMsg", t("bkErr_" + (r.data?.error || "x")), false);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([r.data.file], { type: "text/plain" }));
    a.download = r.data.name;
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    el.querySelector("#bkP1").value = el.querySelector("#bkP2").value = "";
    msg("#bkMsg", t("bkDone", { name: r.data.name, size: kb(r.data.size) }));
    el.querySelector(".bk-never")?.classList.remove("bk-never");
  };
  let text = "";
  el.querySelector("#bkFile").onchange = async (e) => { text = e.target.files[0] ? await e.target.files[0].text() : ""; el.querySelector("#bkFound").innerHTML = ""; };
  el.querySelector("#bkCheck").onclick = async () => {
    if (!text) return msg("#bkRMsg", t("bkPickFile"), false);
    const pass = el.querySelector("#bkRP").value;
    const r = await api("/api/backup/inspect", { file: text, password: pass });
    if (!r.ok) return msg("#bkRMsg", t("bkErr_" + (r.data?.error || "x")), false);
    msg("#bkRMsg", "");
    el.querySelector("#bkFound").innerHTML = `<div class="bk-found"><b>${t("bkFound", { when: day(r.data.made) })}</b>${summaryHtml(r.data)}
      <p class="mini">${t("bkReplace")}</p>
      <label class="bk-confirm"><input type="checkbox" id="bkSure"> ${t("bkSure")}</label>
      <button class="btn primary" id="bkDo" disabled>${t("bkDo")}</button></div>`;
    el.querySelector("#bkSure").onchange = (e) => { el.querySelector("#bkDo").disabled = !e.target.checked; };
    el.querySelector("#bkDo").onclick = async () => {
      const x = await api("/api/backup/restore", { file: text, password: pass, confirm: "restore" });
      if (!x.ok) return msg("#bkRMsg", t("bkErr_" + (x.data?.error || "x")), false);
      el.querySelector("#bkFound").innerHTML = `<p class="bk-ok">${t("bkRestored")}</p>`;
      setTimeout(() => location.reload(), 1600);      // every page reads the restored settings again
    };
  };
}
