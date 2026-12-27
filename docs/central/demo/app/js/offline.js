// Offline licence activation: the request code goes to HCK Labs, a signed licence file comes back
// and is loaded here. Used in Your account, in the first setup and on the welcome window.
// Simulated: the demo signs files with a DEMO key on this computer; nothing is sent anywhere.
import { lang, t } from "./i18n.js";
import { api } from "./store.js";
import { esc } from "./shell.js";
import { help } from "./help.js";
import { copyText, download } from "./csv.js";

export async function loadOffline() {
  const r = await api("/api/licence/offline");
  return r.ok ? r.data : null;
}

const day = (ts) => new Date(ts * 1000).toLocaleDateString(lang() === "pl" ? "pl-PL" : "en-GB", { day: "numeric", month: "long", year: "numeric" });
const date = (iso) => day(Date.parse(iso + "Z") / 1000);

export function offlineHtml(p, { compact = false } = {}) {
  const L = p.loaded;
  const err = p.last_error ? `<div class="of-err" role="alert"><b>${t("ofE_" + p.last_error + "_t")}</b><span>${t("ofE_" + p.last_error)}</span></div>` : "";
  const loaded = L ? `<div class="of-ok ${L.ask_due || L.ended ? "due" : ""}">
      <div class="of-ok-h"><span class="pillst ${!p.active ? "grey" : L.ended ? "bad" : L.ask_due ? "warn" : "ok"}">${t(!p.active ? "ofIdle" : L.ended ? "ofEnded" : L.ask_due ? "ofDue" : "ofActive")}</span><span class="ro-chip">${t("ofDemoFile")}</span></div>
      <dl class="of-dl"><dt>${t("ofOrg")}</dt><dd><b>${esc(L.organisation)}</b></dd>
        <dt>${t("ofEdition")}</dt><dd><b>${t("ed_" + L.edition)}</b> <span class="mini">${t("ed_" + L.edition + "_s")}</span></dd>
        <dt>${t("ofPlan")}</dt><dd>${t("ofPlanN", { n: L.pcs })} · ${t("ofPaired", { n: p.plan.paired })}${p.plan.outside.length ? ` · <span class="of-out">${t("ofOutside", { n: p.plan.outside.length })}</span>` : ""}</dd>
        <dt>${t("ofValid")}</dt><dd>${date(L.valid_from)} · ${date(L.valid_until)} <span class="mini">(${t("ofDaysLeft", { n: L.days_to_end })})</span></dd>
        <dt>${t("ofAskEvery")}</dt><dd>${t("ofMonths", { n: L.ask_every_months })}</dd>
        <dt>${t("ofNextAsk")}</dt><dd><b>${day(L.next_ask)}</b> <span class="of-count">${L.ask_due ? t("ofAskNow") : t("ofInDays", { n: L.days_to_ask })}</span></dd>
        <dt>${t("ofLicId")}</dt><dd><code>${esc(L.licence_id)}</code></dd></dl>
      ${p.plan.outside.length ? `<p class="mini">${t("ofOutsideWhy", { n: p.plan.pcs })} ${p.plan.outside.slice(0, 12).map(esc).join(", ")}${p.plan.outside.length > 12 ? "…" : ""}</p>` : ""}
      <p class="mini">${t("ofGrace")}</p></div>` : "";
  return `<div class="of">
    <h3>${t("ofTitle")} ${compact ? "" : help("offline")}</h3>
    ${compact ? "" : `<p class="mini">${t("ofWhat")}</p>`}
    ${loaded}${err}
    <ol class="of-steps">
      <li><b>${t("ofS1")}</b><div class="of-code"><code id="ofCode">${esc(p.request_code)}</code>
        <button class="btn sm" id="ofCopy" type="button">${t("ofCopy")}</button><a class="btn sm" href="#/support?subject=${encodeURIComponent(t("ofSupportSubj", { code: p.request_code }))}">${t("ofSupport")}</a><a class="btn sm" href="${esc(p.mailto)}">${t("ofMail")}</a></div>
        <span class="mini">${t("ofCodeWhat")}</span></li>
      <li><b>${t("ofS2")}</b><span class="mini">${t("ofS2s")}</span></li>
      <li><b>${t("ofS3")}</b><div class="of-load"><label class="btn sm primary"><input type="file" id="ofFile" accept=".json,.pcwc,.txt,application/json,text/plain" hidden>${t("ofLoad")}</label>
        ${L ? `<button class="btn sm ghost" id="ofForget" type="button">${t("ofForget")}</button>` : ""}</div></li></ol>
    <details class="of-demo" ${L ? "" : "open"}><summary>${t("ofDemoT")} <span class="ro-chip">${t("simulated")}</span></summary>
      <p class="mini">${t("ofDemoS")}</p>
      <div class="of-gen">
        <label>${t("ofPlan")}<select id="ofPcs">${p.plans.map((n) => `<option value="${n}" ${n === 20 ? "selected" : ""}>${t("ofPlanN", { n })} · ${t(n <= p.free_pcs ? "ed_free" : "ed_paid")}</option>`).join("")}</select></label>
        <label>${t("ofTerm")}<select id="ofTerm">${p.months.map((n) => `<option value="${n}" ${n === 12 ? "selected" : ""}>${t("ofMonths", { n })}</option>`).join("")}</select></label>
        <label>${t("ofAskEvery")}<select id="ofAsk">${p.months.map((n) => `<option value="${n}" ${n === 3 ? "selected" : ""}>${t("ofMonths", { n })}</option>`).join("")}</select></label>
        <label>${t("ofVariant")}<select id="ofVar">${["ok", "edited", "other", "expired", "clock"].map((v) => `<option value="${v}">${t("ofV_" + v)}</option>`).join("")}</select></label>
        <button class="btn sm" id="ofGen" type="button">${t("ofGen")}</button></div>
      <div id="ofMade"></div></details>
    <p class="mini of-msg" id="ofMsg" role="status"></p></div>`;
}

// onChange(payload, message) redraws the card. Errors from loading stay on the card until the next try.
export function wireOffline(el, { onChange } = {}) {
  const msg = (s) => { const m = el.querySelector("#ofMsg"); if (m) m.textContent = s; };
  el.querySelector("#ofCopy").onclick = async () => msg((await copyText(el.querySelector("#ofCode").textContent)) ? t("ofCopied") : "");
  const load = async (text, pretend) => {
    const r = await api("/api/licence/offline/load", { text, ...(pretend ? { pretend_clock_back: true } : {}) });
    onChange?.(r.data, r.ok ? t("ofLoadedOk") : "");
  };
  el.querySelector("#ofFile").onchange = (e) => {
    const f = e.target.files[0];
    if (!f) return;
    if (f.size > 20000) { msg(t("ofE_bad_file")); return; }
    const rd = new FileReader();
    rd.onload = () => load(String(rd.result));
    rd.readAsText(f);
  };
  el.querySelector("#ofForget")?.addEventListener("click", async () => {
    const r = await api("/api/licence/offline/forget", {});
    onChange?.(r.data, t("ofForgotten"));
  });
  el.querySelector("#ofGen").onclick = async () => {
    const v = (id) => el.querySelector(id).value;
    const r = await api("/api/licence/offline/demo_file", { pcs: Number(v("#ofPcs")), term: Number(v("#ofTerm")), ask: Number(v("#ofAsk")), variant: v("#ofVar") });
    const box = el.querySelector("#ofMade");
    if (!r.ok) { box.innerHTML = `<p class="cf-err">${t("ofGenErr_" + r.data.error)}</p>`; return; }
    box.innerHTML = `<div class="of-file"><span>📄 <code>${esc(r.data.name)}</code> · ${t("ofV_" + r.data.variant)}</span>
      <button class="btn sm primary" id="ofUse" type="button">${t("ofUse")}</button><button class="btn sm" id="ofSave" type="button">${t("ofSave")}</button>
      <details><summary class="mini">${t("ofPeek")}</summary><pre class="mono">${esc(r.data.text)}</pre></details></div>`;
    box.querySelector("#ofUse").onclick = () => load(r.data.text, r.data.variant === "clock");
    box.querySelector("#ofSave").onclick = () => download(r.data.name, r.data.text, { footer: false, type: "application/json" });
  };
}
