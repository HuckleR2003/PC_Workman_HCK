// Welcome window: licence (simulated), admin sign-in, then the start centre.
import { lang, setLang, t } from "../i18n.js";
import { api, refreshStatus, store } from "../store.js";
import { I, keyClick, logo } from "../shell.js";
import { mountScene } from "../scene.js";
import { loadOffline, offlineHtml, wireOffline } from "../offline.js";
import { mountBackup } from "../backup.js";

const info = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#7c7f99" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.3"/></svg>`;
const shield = (c, ok) => `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="2"><path d="M12 3l7.5 3v5.5c0 4.6-3.2 8.2-7.5 9.5-4.3-1.3-7.5-4.9-7.5-9.5V6z"/>${ok ? '<path d="M8.5 12l2.5 2.5 4.5-5"/>' : '<path d="M12 8v5M12 16v.3"/>'}</svg>`;
const fmtDate = (iso) => iso ? new Date(iso + "T12:00:00").toLocaleDateString(lang() === "pl" ? "pl-PL" : "en-GB") : "";

let stopScene = null;
let step = null;       // "key" | "code" | "login" | "hub"
let sentTo = "";
let askCode = false;   // the account has two-step sign-in on: the server said so after the password

export async function welcomeView(params) {
  await refreshStatus();
  const lic = store.status.licence;
  const devStep = store.status.dev_skip_login ? new URLSearchParams(location.search).get("step") : null;
  if (devStep) { step = devStep; sentTo = "it-admin@north…school.example"; store.pendingKey = "PCWC-7Q4M-2KHD-91XA-R8TN"; return render(); }
  const inside = store.status.signed_in && lic.server_live;
  if (params.get("hub") === "1" && inside) step = "hub";
  else if (step === "code" && !lic.server_live) step = "code";
  else if (step === "hub" && inside) step = "hub";
  else step = inside && store.win === "welcome" ? "hub" : lic.server_live ? "login" : "key";
  render();
}

// Settings > "Open the welcome window": straight to the start centre, no sign-in again.
export async function showHub() {
  await refreshStatus();
  if (store.status.signed_in && store.status.licence.server_live) { step = "hub"; render(); }
}

// In the welcome window, its options open the page in the main window; the
// welcome window stays. In one browser tab they are ordinary links (Back returns here).
async function openPlace(hash) {
  if (store.win !== "welcome") { location.hash = hash; return; }
  const [route, query] = hash.replace(/^#\/?/, "").split("?");
  const r = await api("/api/ui/open", { route, query: query || "" });
  const toast = document.getElementById("toast");
  if (toast && r.ok) { toast.textContent = t("openedInMain"); toast.classList.add("on"); setTimeout(() => toast.classList.remove("on"), 1800); }
}

function render(error = "") {
  if (stopScene) stopScene();
  const st = store.status, lic = st.licence, live = lic.server_live, demo = !!st.demo;
  const demoPill = demo ? `<span class="demo-pill">${t("demoLabel")}</span>` : "";
  const pcs = st.fleet.size, waiting = st.fleet.unpaired;
  let form = "";
  if (step === "key") {
    const exp = lic.status === "expired";
    form = (exp ? `<div class="lic grace" style="border-color:rgba(239,68,68,.45);background:linear-gradient(120deg,rgba(239,68,68,.10),rgba(239,68,68,.02));margin-bottom:16px"><div class="ic" style="background:rgba(239,68,68,.15)">${shield("#f87171", false)}</div><div><b>${t("licEx", { until: fmtDate(lic.valid_until) })}</b><p>${t("licExP")}</p></div></div>` : "") +
      (demo ? `<div class="field"><label for="key">${t("demoKey")}</label><input id="key" class="input" spellcheck="false" autocomplete="off" maxlength="24" value="${st.demo_key}"></div>
       <div class="hint">${info}<span>${t("demoKeyHint")}</span></div>` :
      `<div class="field"><label for="key">${t("key")}<a>${t("where")}</a></label><input id="key" class="input" spellcheck="false" autocomplete="off" placeholder="PCWC-XXXX-XXXX-XXXX-XXXX" maxlength="24"></div>
       <div class="hint">${info}<span>${t("keyHint")}</span></div>`)
      + `<details class="w-off" id="wOffD"><summary>${t("wOffline")}</summary><div id="wOff"></div></details>`
      + (st.licence.status === "none" ? `<details class="w-off" id="wBkD"><summary>${t("wBackup")}</summary><div class="bk" id="wBk"></div></details>` : "");
  } else if (step === "code") {
    form = `<div class="field"><label>${t("key")}<a id="changeKey" href="#">${t("changeKey")}</a></label><div class="input ro">${store.pendingKey || ""}</div></div>
      <div class="field" style="margin-top:16px"><label>${t("code")}<span style="color:var(--dim);font-weight:500">${t("sentTo", { email: sentTo })}</span></label>
      <div class="codes">${[0, 1, 2, 3, 4, 5].map((i) => `<input inputmode="numeric" maxlength="1" data-c="${i}">`).join("")}</div></div>
      <div class="hint">${info}<span>${t("codeHint")}</span></div>`;
  } else if (step === "login") {
    const g = lic.status === "grace";
    form = `<div class="lic ${g ? "grace" : ""}"><div class="ic">${shield(g ? "#f5b400" : "#34d399", !g)}</div><div>
        <b>${g ? t("licGr", { until: fmtDate(lic.valid_until) }) : t("licOk", { org: lic.organisation })}</b>
        <p>${g ? t("licGrP", { d: lic.grace_days_left }) : t(st.licence_mode === "offline" ? "licOkPOff" : "licOkP", { max: lic.max_pcs, until: fmtDate(lic.valid_until), next: lic.next_online_check_days })}</p>
        ${g ? `<p style="margin-top:6px"><a style="color:#fcd34d;font-weight:600">${t("renew")} →</a></p>` : ""}</div></div>
      ${demo ? `<input id="user" type="hidden" value="admin"><input id="pass" type="hidden" value="">` : `<div class="row2"><div class="field"><label for="user">${t("user")}</label><input id="user" class="input sans" value="admin" autocomplete="username"></div>
        <div class="field"><label for="pass">${t("pass")}</label><input id="pass" class="input" type="password" autocomplete="current-password"></div></div>
      <button class="hello" id="hello"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#a78bfa" stroke-width="1.8"><circle cx="12" cy="12" r="9"/><path d="M8.5 10v1M15.5 10v1M8.5 15c2 2 5 2 7 0"/></svg>${t("hello")} <span class="mini">(${t("helloSim")})</span></button>`}
      ${st.twostep?.enabled || askCode ? `<div class="field" style="margin-top:12px"><label for="totp">${t("tsCodeL")}<span style="color:var(--dim);font-weight:500">${t("tsLoginHint")}</span></label>
        <input id="totp" class="input" inputmode="numeric" autocomplete="one-time-code" maxlength="11" placeholder="123456">
        ${st.twostep.demo_code ? `<div class="hint"><span>${t("tsDemoCode")} <code>${st.twostep.demo_code}</code></span></div>` : ""}</div>` : ""}`;
  }
  const sim = demo ? (step === "login" ? t("demoLoginHint") : "") : step === "key" || step === "code" ? t("simHint") : step === "login" ? t("loginHint") : "";
  const hub = `<div class="hub">
      <div class="hc main"><div class="hi">${I.pulse}</div><b>${t("q")}</b><span>${t("qs")}</span><ul><li><a href="#/tests">${t("q1")}</a></li><li><a href="#/dashboard">${t("q2")}</a></li><li><a href="#/reports">${t("q3")}</a></li></ul></div>
      <div class="hc"><div class="hi">${I.cog}</div><b>${t("cfg")}</b><span>${t("cfgs")}</span><ul><li><a href="#/setup?from=welcome">${t("suTitle")}</a></li><li><a href="#/rooms">${t("c1")}</a></li><li><a href="#/network">${t("c2")}</a></li><li><a href="#/central">${t("c3")}</a></li></ul></div>
      <div class="hc"><div class="hi">${I.doc}</div><b>${t("learn")}</b><span>${t("learns")}</span><ul><li><a href="#/support">${t("l1")}</a></li><li><a href="#/support">${t("l2")}</a></li><li><a href="#/support">${t("l3")}</a></li></ul></div></div>
      <p class="mini" style="margin-top:16px">${t("hubNote")}</p>
      <a class="wsup" href="#/support">${I.star}<span>${t("hubSupport")}</span></a>`;
  const btn = { key: demo ? [t("demoStart"), t("demoStartS")] : [t("check"), t("checkS")], code: [t("activate"), t("activateS")], login: [t("next"), t("nextS")], hub: [t("open"), t("openS")] }[step];
  const stepOn = { key: 1, code: 2, login: 3, hub: 4 }[step];

  document.getElementById("app").innerHTML = `
  <div class="win">
    <div class="chrome">${logo(18)}<span>PC Workman Central</span><span style="color:#3d4160">·</span><span>v${st.version}</span>${demoPill}
      ${st.dev_tools ? `<label class="simsel">${t("simulated")}
        <select id="simLic">${["none", "active", "grace", "expired"].map((s) => `<option value="${s}" ${lic.status === s ? "selected" : ""}>${s.toUpperCase()}</option>`).join("")}</select></label>` : ""}
      <div class="lang" style="margin-left:auto"><span data-lang="en" class="${lang() === "en" ? "on" : ""}" aria-pressed="${lang() === "en"}" lang="en">EN</span><span data-lang="pl" class="${lang() === "pl" ? "on" : ""}" aria-pressed="${lang() === "pl"}" lang="pl">PL</span></div></div>
    <main class="wbody">
      <div class="left">
        <div class="eyebrow">${logo(16)} ${step === "hub" ? t("welcomeBack") : t("welcome")}</div>
        <h1 class="title"><span>PC Workman</span><em>Central</em></h1>
        ${step === "hub" ? `<p class="desc lead">${t("hubT")}</p><p class="desc" style="margin-top:6px">${t("hubP", { p: pcs - waiting, w: waiting })}</p>${hub}` :
          `<p class="desc">${t("wDesc")}</p><div class="facts"><span>${t("f1")}</span><span>${t("f2")}</span><span>${t("f3")}</span></div>
           <div class="form">${form}<div class="err" id="err">${error}</div>${sim ? `<div class="simnote">${sim}</div>` : ""}<a class="wsup small" href="#/support?cat=licence">${t("supLock")} →</a></div>`}
      </div>
      <div class="right"><svg id="scene" viewBox="0 0 840 732" preserveAspectRatio="xMidYMid meet"></svg><div class="browser" id="browser"></div></div>
    </main>
    <div class="toast" id="toast" role="status"></div>
    <div class="bottom">
      <div class="srv"><span class="tag">${t("srv")}</span>
        <span class="val">${live ? `<span class="liveb"><span class="dot-live"></span>LIVE</span>${st.live_url ? `<a class="lurl" href="${st.live_url}" target="_blank" rel="noopener">${st.live_url}</a>` : ""}${lic.status === "grace" ? `<span class="gr">${t("graceLeftShort", { d: lic.grace_days_left })}</span>` : ""}`
          : `<span class="need"><span class="d"></span>${t("needCheck")}</span>`}</span>${demoPill}</div>
      <div class="go"><div class="steps">${[1, 2, 3, 4].map((i) => `<i class="${i <= stepOn ? "on" : ""}"></i>`).join("")}</div>
        <div class="lbl"><b>${btn[0]}</b><span>${btn[1]}</span></div>
        <button class="gb" id="go" aria-label="${btn[0]}"><svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M9 5l7 7-7 7"/></svg></button></div>
    </div>
  </div>`;

  stopScene = mountScene(document.getElementById("scene"), document.getElementById("browser"), { mode: step === "hub" ? "hub" : live ? "live" : "none", pcs });
  wire();
}

// Offline activation from the welcome window: a good licence file opens the sign-in step.
async function drawWelcomeOffline(p, msg) {
  const box = document.getElementById("wOff");
  p = p || await loadOffline();
  if (!box || !p) return;
  box.innerHTML = offlineHtml(p, { compact: true });
  wireOffline(box, { onChange: async (np, m) => {
    await refreshStatus();
    if (store.status.licence.server_live && np.loaded) { step = "login"; return render(); }
    drawWelcomeOffline(np, m);
  } });
  if (msg) box.querySelector("#ofMsg").textContent = msg;
}

function wire() {
  const wb = document.getElementById("wBkD");
  if (wb) wb.addEventListener("toggle", () => { if (wb.open && !wb.dataset.done) { wb.dataset.done = "1"; mountBackup(document.getElementById("wBk"), "welcome"); } });
  const wo = document.getElementById("wOffD");
  if (wo) wo.addEventListener("toggle", () => { if (wo.open && !document.getElementById("wOff").innerHTML) drawWelcomeOffline(); });
  document.querySelectorAll("[data-lang]").forEach((el) => { el.addEventListener("click", () => { setLang(el.dataset.lang); render(); }); keyClick(el); });
  document.getElementById("simLic")?.addEventListener("change", async (e) => {
    await api("/api/licence/simulate", { status: e.target.value });
    await refreshStatus();
    step = store.status.licence.server_live ? "login" : "key";
    render();
  });
  document.getElementById("go").addEventListener("click", next);
  document.querySelectorAll(".win input").forEach((i) => i.addEventListener("keydown", (e) => { if (e.key === "Enter") next(); }));
  const key = document.getElementById("key");
  if (key) {
    key.focus();
    key.addEventListener("input", () => {
      const raw = key.value.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 20);
      key.value = raw.match(/.{1,4}/g)?.join("-") ?? "";
    });
  }
  const codes = [...document.querySelectorAll(".codes input")];
  codes.forEach((c, i) => {
    c.addEventListener("input", () => { c.value = c.value.replace(/\D/g, "").slice(-1); if (c.value && codes[i + 1]) codes[i + 1].focus(); });
    c.addEventListener("keydown", (e) => { if (e.key === "Backspace" && !c.value && codes[i - 1]) codes[i - 1].focus(); });
  });
  if (codes[0]) codes[0].focus();
  const pass = document.getElementById("pass"); if (pass) pass.focus();
  document.querySelectorAll(".hub a[href^='#/'], a.wsup").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); openPlace(a.getAttribute("href")); }));
  const ck = document.getElementById("changeKey");
  if (ck) ck.addEventListener("click", (e) => { e.preventDefault(); step = "key"; render(); });
  const hello = document.getElementById("hello");
  if (hello) hello.addEventListener("click", () => { document.getElementById("pass").value = "windows-hello"; next(); });
}

async function next() {
  const err = (code) => { const e = document.getElementById("err"); if (e) e.textContent = t("err_" + code); };
  if (step === "key") {
    const key = document.getElementById("key").value;
    const r = await api("/api/licence/activate", { key });
    if (!r.ok) return err(r.data.error || "net");
    if (r.data.demo) { await refreshStatus(); step = "hub"; return render(); }
    store.pendingKey = key; sentTo = r.data.sent_to; step = "code"; return render();
  }
  if (step === "code") {
    const code = [...document.querySelectorAll(".codes input")].map((c) => c.value).join("");
    const r = await api("/api/licence/confirm", { code });
    if (!r.ok) return err(r.data.error || "net");
    await refreshStatus(); step = "login"; return render();
  }
  if (step === "login") {
    const user = document.getElementById("user").value, pass = document.getElementById("pass").value;
    const r = await api("/api/session/login", { user, password: pass, code: document.getElementById("totp")?.value || "" });
    if (!r.ok && r.data.error === "code_required" && !askCode) {      // show the code field, keep what was typed
      askCode = true; render();
      document.getElementById("user").value = user; document.getElementById("pass").value = pass;
      document.getElementById("totp")?.focus();
      return err("code_required");
    }
    if (!r.ok) return err(r.data.error || "net");
    askCode = false;
    await refreshStatus();
    step = "hub"; return render();
  }
  if (step === "hub") {
    if (store.win === "welcome") return openPlace("#/dashboard");
    if (stopScene) stopScene();
    location.hash = "#/dashboard";
  }
}

export function leaveWelcome() { if (stopScene) { stopScene(); stopScene = null; } }
