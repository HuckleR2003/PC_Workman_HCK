// The main window before the licence is checked and the admin signed in:
// the program is visible behind a calm overlay, never an empty window.
import { t } from "../i18n.js";
import { store } from "../store.js";
import { shell } from "../shell.js";
import { openWelcome } from "../nav.js";
import { logo } from "../shell.js";

const tick = '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';

export function lockView() {
  const st = store.status, lic = st.licence;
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
