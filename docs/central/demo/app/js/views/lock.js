// The main window before the licence is checked and the admin signed in:
// the program is visible behind a calm overlay, never an empty window.
import { t } from "../i18n.js";
import { api, refreshStatus, store } from "../store.js";
import { esc } from "../shell.js";
import { shell } from "../shell.js";
import { openWelcome } from "../nav.js";
import { logo } from "../shell.js";

const tick = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';

// "Lock now" (avatar menu, Ctrl+Shift+L, Account page): the server locks, the router shows the card.
export async function lockNow(reason = "manual") {
  const r = await api("/api/screen/lock", { reason });
  await refreshStatus();
  if (reason === "wall" && r.ok) { location.hash = "#/wall"; return; }
  window.dispatchEvent(new Event("pcwc:locked"));
}

const hhmm = (s) => new Date(s * 1000).toLocaleTimeString(document.documentElement.lang || "en", { hour: "2-digit", minute: "2-digit" });

// Locked after some minutes without activity, or by Lock now: the page stays behind, one sentence says why,
// collecting goes on, and unlocking returns to the same page.
function screenLockCard(st) {
  const sc = st.screen, noPass = st.demo || st.dev_skip_login, code = !noPass && st.twostep?.enabled;
  const content = shell("overview", "", t("dashTitle"));
  content.innerHTML = `<div class="lock-skel" aria-hidden="true">${'<div class="sk-kpi"></div>'.repeat(5)}
    <div class="sk-honey">${Array.from({ length: st.fleet.size }, () => "<i></i>").join("")}</div></div>`;
  const overlay = document.createElement("div");
  overlay.className = "lock lock-screen";
  overlay.id = "lock";
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-modal", "true");
  overlay.setAttribute("aria-labelledby", "lkT");
  overlay.innerHTML = `<form class="lock-card" id="lkForm" autocomplete="off">
      <div class="lock-logo">${logo(54)}</div>
      <h2 id="lkT">${sc.reason === "idle" ? t("lkIdle", { n: sc.idle_min }) : t("lkManual")}</h2>
      <p>${t("lkSince", { at: sc.at ? hhmm(sc.at) : "" })}</p>
      <p class="lk-collect"><span class="lk-dot"></span>${t("lkCollect")}</p>
      ${noPass ? `<p class="mini lk-demo">${t(st.demo ? "lkNoPassDemo" : "lkNoPassDev")}</p>`
        : `<label class="lk-f"><span>${t("lkPass")}</span><input type="password" id="lkPass" autocomplete="current-password" required></label>`}
      ${code ? `<label class="lk-f"><span>${t("lkCode")}</span><input id="lkCode" inputmode="numeric" maxlength="6" autocomplete="one-time-code" required></label>` : ""}
      <p class="lk-err" id="lkErr" role="alert"></p>
      <button class="btn primary" id="lkGo" type="submit">${t("lkUnlock")}</button>
      <button class="btn" id="lkWall" type="button">${t("lkWall")}</button>
      <p class="mini lk-place">${t("lkPlace")}</p>
    </form>`;
  document.getElementById("app").appendChild(overlay);
  (overlay.querySelector("#lkPass") || overlay.querySelector("#lkGo")).focus();
  overlay.querySelector("#lkForm").onsubmit = async (e) => {
    e.preventDefault();
    const r = await api("/api/session/unlock", { password: overlay.querySelector("#lkPass")?.value || "", code: overlay.querySelector("#lkCode")?.value || "" });
    if (!r.ok) { overlay.querySelector("#lkErr").textContent = t("lkErr_" + (r.data?.error || "x")); overlay.querySelector("#lkPass")?.select(); return; }
    await refreshStatus();
    window.dispatchEvent(new Event("pcwc:locked"));      // the router opens the page the admin was on
  };
  overlay.querySelector("#lkWall").onclick = () => lockNow("wall");
  return () => overlay.remove();
}

export function lockView() {
  const st = store.status, lic = st.licence;
  if (st.screen?.locked && lic.server_live) return screenLockCard(st);
  const n = st.fleet.size;
  const content = shell("overview", "", t("dashTitle"));
  // Behind the overlay: the fleet as grey tiles, waiting.
  content.innerHTML = `<div class="lock-skel" aria-hidden="true">${'<div class="sk-kpi"></div>'.repeat(5)}
    <div class="sk-honey">${Array.from({ length: n }, () => "<i></i>").join("")}</div></div>`;
  const step = (ok, title, sub, i) => `<li class="${ok ? "done" : i === 0 || ok === null ? "" : "wait"}"><span class="dot">${ok ? tick : i + 1}</span><div><b>${title}</b><small>${sub}</small></div></li>`;
  const licOk = lic.server_live, inOk = licOk && st.signed_in;
  const overlay = document.createElement("div");
  overlay.className = "lock";
  overlay.id = "lock";
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-modal", "true");
  overlay.innerHTML = `<div class="lock-card">
      <div class="lock-logo">${logo(54)}<span class="pulse"></span></div>
      <h2>${t("lockTitle")}</h2>
      <p>${t("lockText")}</p>
      <ol class="lock-steps">
        ${step(licOk, t("lockStep1"), licOk ? t("lockStep1ok", { org: lic.organisation }) : t("lockStep1no"), 0)}
        ${step(inOk, t("lockStep2"), inOk ? t("lockStep2ok") : t("lockStep2no"), 1)}
        ${step(false, t("lockStep3"), t("lockPcs", { n }), 2)}
      </ol>
      <button class="btn primary" id="lockShow">${t("lockShow")}</button>
      <a class="lock-sup" href="#/support?cat=licence">${t("supLock")} →</a>
      ${st.demo ? `<div class="lock-demo"><span class="demo-pill">${t("demoLabel")}</span></div>` : ""}
    </div>`;
  document.getElementById("app").appendChild(overlay);
  document.getElementById("lockShow").onclick = openWelcome;
  return () => overlay.remove();
}
