// The monthly licence check: the only connection outside the school network, and only with the
// admin's consent. Shows the exact line that would be sent, the last and the next check, and what
// happens without consent. Used in the first setup and in Your account. Simulated: nothing is sent.
import { t } from "./i18n.js";
import { api } from "./store.js";
import { esc } from "./shell.js";
import { when } from "./when.js";
import { loadOffline, offlineHtml, wireOffline } from "./offline.js";

export async function loadLicenceCheck() {
  const r = await api("/api/licence/check");
  return r.ok ? r.data : null;
}

export function licenceCheckHtml(p, { setup = false } = {}) {
  const fields = p.fields.map((f) => `<li><code>${f}</code> <b>${esc(String(p.line[f] ?? t("lcNone")))}</b><span class="mini">${t("lcF_" + f)}</span></li>`).join("");
  const state = p.consent === true ? `<span class="pillst ok">${t("lcOn")}</span>` : p.consent === false ? `<span class="pillst grey">${t("lcOff")}</span>` : `<span class="pillst warn">${t("lcAsk")}</span>`;
  return `<div class="lc">
    <div class="lc-head">${state}<span class="ro-chip">${t("simulated")}</span></div>
    <p>${t("lcWhat", { d: p.every_days })}</p>
    <div class="lc-line"><span class="mini">${t("lcLineT")}</span><pre class="mono">${esc(p.line_text)}</pre><ul>${fields}</ul>
      <p class="mini">${t("lcNever")}</p></div>
    <div class="lc-choice" role="radiogroup" aria-label="${t("lcChoose")}">
      <label class="su-card ${p.consent === true ? "on" : ""}"><input type="radio" name="lcAllow" value="yes" ${p.consent === true ? "checked" : ""}><b>${t("lcYes")}</b><span>${t("lcYesSub", { d: p.every_days })}</span></label>
      <label class="su-card ${p.consent === false ? "on" : ""}"><input type="radio" name="lcAllow" value="no" ${p.consent === false ? "checked" : ""}><b>${t("lcNo")}</b><span>${t("lcNoSub")}</span></label></div>
    <p class="mini lc-without"><b>${t("lcWithoutT")}</b> ${t("lcWithout")}</p>
    <div class="of-wrap" id="ofWrap" ${p.consent === false ? "" : "hidden"}></div>
    ${setup ? "" : `<div class="lc-dates"><div><span class="mini">${t("lcLast")}</span><b>${p.last ? when(p.last) : t("lcNever0")}</b></div>
      <div><span class="mini">${t("lcNext")}</span><b>${p.next ? when(p.next) : p.consent === true ? t("lcSoon") : t("lcNoNext")}</b></div>
      <button class="btn sm" id="lcRun" ${p.consent === true ? "" : "disabled"} title="${p.consent === true ? "" : t("lcRunNeeds")}">${t("lcRun")}</button></div>
      ${p.history.length ? `<details class="lc-hist"><summary>${t("lcHist", { n: p.history.length })}</summary><ul>${p.history.map((h) => `<li>${when(h.at)} · <code>${esc(JSON.stringify(h.line))}</code> · ${t("lcSimOk")}</li>`).join("")}</ul></details>` : ""}`}
    <p class="mini lc-msg" id="lcMsg" role="status"></p></div>`;
}

// Wires the choice (saved at once outside the setup) and "Check now". onChange gets the new payload.
export function wireLicenceCheck(el, { setup = false, onChange } = {}) {
  const wrap = el.querySelector("#ofWrap");
  const drawOffline = async (p, m) => {
    p = p || await loadOffline();
    if (!p || !wrap) return;
    wrap.innerHTML = offlineHtml(p);
    wireOffline(wrap, { onChange: async (np, msg) => { await drawOffline(np, msg); document.dispatchEvent(new CustomEvent("pcwc-licence")); } });
    if (m) wrap.querySelector("#ofMsg").textContent = m;
  };
  if (wrap && !wrap.hidden) drawOffline();
  el.querySelectorAll('input[name="lcAllow"]').forEach((i) => (i.onchange = async () => {
    el.querySelectorAll('input[name="lcAllow"]').forEach((x) => x.closest(".su-card").classList.toggle("on", x.checked));
    if (wrap) { wrap.hidden = i.value !== "no"; if (!wrap.hidden && !wrap.innerHTML) drawOffline(); }
    if (setup) return;
    const r = await api("/api/licence/check/consent", { allow: i.value === "yes" });
    if (r.ok) onChange?.(r.data);
  }));
  const run = el.querySelector("#lcRun");
  if (run) run.onclick = async () => {
    const r = await api("/api/licence/check/run", {});
    if (r.ok) onChange?.(r.data, t("lcRanOk"));
    else el.querySelector("#lcMsg").textContent = t("lcErr_" + r.data.error);
  };
}

export const chosen = (el) => { const c = el.querySelector('input[name="lcAllow"]:checked'); return c ? c.value === "yes" : null; };
