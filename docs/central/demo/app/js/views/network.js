// Network settings: where Central listens, who may open the page, the certificate,
// an agent connection test and "Why don't I see a PC?" (the same check Tests and quality opens).
// In this build the server always stays on 127.0.0.1: the page says so next to the saved setting.
import { roomName, t } from "../i18n.js";
import { api, loadConfig, onFleet, startPolling, store } from "../store.js";
import { esc, shell, updateBadges } from "../shell.js";
import { fieldHtml, readSection, saveSection, showErrors } from "../form.js";
import { when } from "../when.js";
import { AGENT_PORT, fwLine, fwPort, fwProfilesHtml } from "../firewall.js";
import { simBadge } from "../simbadge.js";

const PRINT = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M7 8V3.5h10V8M7 17H4.5v-7.5h15V17H17"/><rect x="7" y="14" width="10" height="6.5" rx="1"/></svg>';

// One page for whoever runs the school network (an IT company, the district): ports, rule, subnets, what goes out.
async function networkCard() {
  const content = shell("network", t("network"), t("ncTitle"));
  content.innerHTML = `<div class="mg"><div class="card mg-tools no-print"><a class="btn sm" href="#/network">${t("ncBack")}</a><span class="mg-sp"></span>
    <button class="btn sm primary" id="ncPrint">${PRINT} ${t("mgPrint")}</button></div><div id="ncSheet"><p class="mini">${t("loading")}</p></div></div>`;
  document.getElementById("ncPrint").onclick = () => window.print();
  const r = await api("/api/network/card");
  const el = document.getElementById("ncSheet");
  if (!el) return null;
  if (!r.ok) { el.innerHTML = `<div class="card"><p class="mini pad">${t("sxErr")}</p></div>`; return null; }
  const d = r.data, sv = d.server;
  const where = sv.bind === "lan" ? (sv.lan_address || t("ncNoAddr")) : "127.0.0.1";
  const row = (k, v) => `<tr><th>${k}</th><td>${v}</td></tr>`;
  el.innerHTML = `<article class="mg-sheet nc-sheet">
    <div class="mg-head"><div><span class="mg-kicker">${t("ncKicker")}</span><h2>${t("ncTitle")}</h2><p>${t("ncLead")}</p></div>
      <div class="mg-brand">PC Workman Central · ${new Date(d.at * 1000).toLocaleDateString()}</div></div>
    ${d.simulated ? `<p class="nc-sim">${t("ncSim")}</p>` : ""}
    <h3>${t("ncServer")}</h3>
    <table class="nc-tbl">${row(t("ncAddr"), `<code>${esc(where)}</code>`)}
      ${row(t("ncPagePort"), `<code>TCP ${sv.page_port}</code> · ${t("ncPageWho")}`)}
      ${row(t("ncAgentPort"), `<code>TCP ${sv.agent_port}</code> · ${t("ncAgentWho")}`)}
      ${row(t("ncDir"), t("ncDirText"))}
      ${row(t("ncAllow"), d.allow.length ? d.allow.map((a) => `<code>${esc(a)}</code>`).join(" ") : t("ncAllowNone"))}</table>
    <h3>${t("ncRule")}</h3><p>${t("ncRuleText")}</p><code class="nc-code">${esc(fwLine(sv.agent_port))}</code>
    <h3>${t("ncRooms")}</h3>
    <table class="nc-tbl nc-rooms"><tr><th>${t("room")}</th><th>${t("ncPcs")}</th><th>${t("ncSubnet")}</th></tr>
      ${d.rooms.map((x) => `<tr><td>${esc(roomName(x.room))}</td><td>${x.pcs}</td><td>${x.subnets.map((s) => `<code>${esc(s)}</code>`).join(" ")}</td></tr>`).join("")}</table>
    <h3>${t("ncOut")}</h3>
    <ul class="mg-notes"><li>${t(d.outbound.licence_check ? "ncOutLicOn" : "ncOutLicOff")}</li><li>${t(d.outbound.mail ? "ncOutMailOn" : "ncOutMailOff")}</li><li>${t("ncOutNothing")}</li></ul>
    <h3>${t("ncAsk")}</h3><ul class="mg-notes"><li>${t("ncAsk1")}</li><li>${t("ncAsk2", { port: sv.agent_port })}</li><li>${t("ncAsk3")}</li></ul>
  </article>`;
  return null;
}

export async function networkView(params) {
  if (params.get("card") === "1") return networkCard();
  const content = shell("network", t("navSetup"), t("network"));
  await loadConfig();
  if (!store.config) return null;
  const n = () => store.config.values.network;
  const live = store.config.live;
  const port = live.url.split(":").pop();
  content.innerHTML = `<div class="nw">
    <div class="nw-grid">
      <section class="card nw-sec" id="nwListen"><div class="cf-h"><h2>${t("nwListen")}</h2><p>${t("cd_network")}</p></div>
        <div class="kv-box nw-now"><span>${t("nwNow")}</span><b>${esc(live.bind)}:${esc(port)}</b><span>${t("nwSaved")}</span><b id="nwSaved"></b></div>
        <p class="nw-rule">${t("nwDemoRule")}</p>
        <p class="mini nw-local">${t("nwLocal")}</p>
        <div id="nwForm"></div>
        <div class="cf-foot"><button class="btn sm primary" id="nwSave">${t("saveSection")}</button><span class="cf-msg" id="nwMsg" role="status"></span></div>
        <div class="su-box"><b>${t("suFirewall")}</b><p class="mini" id="nwFw"></p>${fwProfilesHtml()}<code class="su-code" id="nwFwLine"></code><div class="simrow">${simBadge("firewall", { compact: true })}<a class="btn sm" href="#/network?card=1">${PRINT} ${t("ncOpen")}</a><a class="btn sm" href="#/guides?g=firewall">${t("gdOpen")}</a></div></div></section>
      <div class="nw-side">
        <section class="card nw-sec" id="nwAccess"><div class="cf-h"><h2>${t("nwAccess")}</h2><p>${t("nwAccessSub")}</p></div>
          <ul class="nw-allow" id="nwAllow"></ul>
          <div class="cf-add"><input type="text" id="nwAddr" maxlength="18" placeholder="${t("nwAddPh")}" aria-label="${t("nwAccess")}"><button class="btn sm" id="nwAddBtn">${t("nwAdd")}</button></div>
          <div class="cf-err" id="f_network_allow_e" role="alert"></div></section>
        <section class="card nw-sec"><div class="cf-h"><h2>${t("nwCert")}</h2></div>
          <p class="nw-cert"><span class="dot grey"></span>${t("nwCertNone")}</p><p class="mini">${t("nwCertPlanned")}</p><div class="simrow">${simBadge("https")}<a class="btn sm" href="#/guides?g=https">${t("gdStart")}</a></div></section>
      </div>
    </div>
    <section class="card nw-sec" id="nwWhyCard"><div class="cf-h"><h2>${t("nwWhy")}</h2><p>${t("nwWhySub")}</p></div>
      <div class="nw-why-in"><input type="text" id="nwPc" list="nwPcs" maxlength="32" placeholder="PC-07" aria-label="${t("nwWhy")}" value="${esc(params.get("pc") || "")}">
        <datalist id="nwPcs"></datalist>
        <button class="btn primary" id="nwWhyBtn">${t("nwWhyBtn")}</button><button class="btn" id="nwTestBtn" title="${t("nwTestSub")}">${t("nwTest")}</button></div>
      <div class="nw-pick" id="nwPick"></div>
      <div id="nwResult" aria-live="polite"></div></section></div>`;

  // -- listening address and port
  function drawForm() {
    const v = n();
    document.getElementById("nwSaved").textContent = (v.bind === "lan" ? v.lan_address || "?" : "127.0.0.1") + ":" + v.port;
    document.getElementById("nwForm").innerHTML = ["bind", "lan_address", "port", "tls"].map((k) => fieldHtml("network", k, v[k], { placeholder: k === "lan_address" ? "10.0.1.20" : "" })).join("");
    const fw = () => {
      const p = document.getElementById("f_network_port").value || v.port;
      document.getElementById("nwFw").textContent = t("suFwText", { port: AGENT_PORT, page: fwPort(p, v.port) });
      document.getElementById("nwFwLine").textContent = fwLine(AGENT_PORT);
      document.querySelector('[data-row="network.lan_address"]').hidden = document.getElementById("f_network_bind").value !== "lan";
    };
    document.getElementById("f_network_port").oninput = fw;
    document.getElementById("f_network_bind").onchange = fw;
    fw();
  }
  document.getElementById("nwSave").onclick = async () => {
    const sec = document.getElementById("nwListen");
    const r = await saveSection("network", readSection(sec, "network"));
    showErrors(sec, "network", r.fields);
    const m = document.getElementById("nwMsg");
    m.innerHTML = r.ok ? t("cfDemoNet") : r.error === "password_first" ? `${t("ce_password_first")} <a href="#/account">${t("ce_password_go")}</a>` : "";
    m.className = "cf-msg " + (r.ok ? "ok" : "bad");
    if (r.ok) drawForm();
  };

  // -- access list
  function drawAllow() {
    document.getElementById("nwAllow").innerHTML = n().allow.map((a) => `<li><code>${esc(a)}</code>${a === "127.0.0.1" ? `<span class="mini">${t("nwAlways")}</span>`
      : `<button class="btn sm" data-del="${esc(a)}" aria-label="${t("nfRemove")} ${esc(a)}">✕</button>`}</li>`).join("");
    document.querySelectorAll("#nwAllow [data-del]").forEach((b) => (b.onclick = () => saveAllow(n().allow.filter((x) => x !== b.dataset.del))));
  }
  async function saveAllow(list) {
    const r = await saveSection("network", { allow: list });
    document.getElementById("f_network_allow_e").innerHTML = r.ok ? "" : r.error === "password_first" ? `${t("ce_password_first")} <a href="#/account">${t("ce_password_go")}</a>`
      : t("ce_" + Object.values(r.fields || { x: "bad_body" })[0]);
    if (r.ok) { document.getElementById("nwAddr").value = ""; drawAllow(); }
  }
  document.getElementById("nwAddBtn").onclick = () => {
    const el = document.getElementById("nwAddr"), a = el.value.trim();
    if (a) return saveAllow([...n().allow, a]);
    document.getElementById("f_network_allow_e").textContent = t("nwAddEmpty");      // say what is needed, never a silent button
    el.focus();
  };
  document.getElementById("nwAddr").onkeydown = (e) => { if (e.key === "Enter") document.getElementById("nwAddBtn").click(); };

  // -- why don't I see a PC / test the connection
  let reveal = null;
  async function check(test) {
    const pc = document.getElementById("nwPc").value.trim();
    const out = document.getElementById("nwResult");
    if (!pc) { document.getElementById("nwPc").focus(); out.innerHTML = `<p class="err">${t("nwNeedPc")}</p>`; return; }
    const r = await api(`/api/network/check?pc=${encodeURIComponent(pc)}`);
    if (!r.ok) { out.innerHTML = `<p class="err">${t("ce_bad_name")}</p>`; return; }
    const d = r.data;
    const params = (s) => ({ pc: esc(d.pc), room: s.room ? esc(roomName(s.room)) : "", seat: s.seat, bind: esc(s.bind || ""), port: s.port,
      when: s.last_seen_s != null ? when(Date.now() / 1000 - s.last_seen_s) : "", s: s.last_seen_s, paired: s.paired, max: s.max_pcs });
    const fix = (s) => {
      if (s.state !== "fail" && s.state !== "warn") return "";
      if (s.id === "paired" || (s.id === "agent" && s.state === "warn")) return `<a class="btn sm" href="#/tests">${t("nf_paired")} →</a>`;
      if (s.id === "listen") return `<button class="btn sm" data-jump>${t("nf_listen")}</button>`;
      return `<span class="nw-fix"><b>${t("nwFix")}:</b> ${t("nf_" + s.id)}</span>`;
    };
    const icon = { ok: "✓", warn: "!", fail: "✕", skip: "·" };
    out.innerHTML = `<div class="nw-res v-${d.verdict}"><div class="nw-verdict"><b>${t("nwV_" + d.verdict)}</b>${d.first ? ` <span>${t("nst_" + d.first)}</span>` : ""}
        ${simBadge("network", { compact: true })}${test && d.timing ? `<span class="mini">${t("nwTiming", { c: d.timing.connect_ms, r: d.timing.reply_ms })}</span>` : ""}</div>
      <ol class="nw-steps">${d.steps.map((s, i) => `<li class="st-${s.state} ${s.id === d.first ? "first" : ""}" style="--i:${i}" hidden><i>${icon[s.state]}</i><div><b>${t("nst_" + s.id)}</b>
        <span>${t(`ns_${s.id}_${s.state}`, params(s))}</span>${s.id === d.first ? fix(s) : ""}</div></li>`).join("")}</ol></div>`;
    out.querySelectorAll("[data-jump]").forEach((a) => (a.onclick = () => { document.getElementById("nwListen").scrollIntoView({ behavior: "smooth" }); document.getElementById("f_network_bind").focus(); }));
    // one step at a time, as a real check would go; with reduced motion all at once
    clearInterval(reveal);
    const items = [...out.querySelectorAll(".nw-steps li")];
    const all = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let k = 0;
    const last = items.length;
    if (all) items.forEach((li) => (li.hidden = false));
    else reveal = setInterval(() => { if (k >= last || !document.body.contains(out)) return clearInterval(reveal); items[k++].hidden = false; }, 110);
  }
  document.getElementById("nwWhyBtn").onclick = () => check(false);
  document.getElementById("nwTestBtn").onclick = () => check(true);
  document.getElementById("nwPc").onkeydown = (e) => { if (e.key === "Enter") check(false); };

  const unsub = onFleet((f) => {
    updateBadges();
    document.getElementById("nwPcs").innerHTML = f.machines.map((m) => `<option value="${m.name}">`).join("");
    const quiet = f.machines.filter((m) => m.agent !== "live");
    document.getElementById("nwPick").innerHTML = quiet.length ? `<span class="mini">${t("nwPick")}</span> ${quiet.map((m) => `<button class="chip" data-pc="${m.name}">${m.name}</button>`).join("")}` : "";
    document.querySelectorAll("#nwPick [data-pc]").forEach((b) => (b.onclick = () => { document.getElementById("nwPc").value = b.dataset.pc; check(false); }));
  });
  drawForm(); drawAllow();
  startPolling();
  if (params.get("pc")) check(false);
  if (params.get("why") === "1") setTimeout(() => document.getElementById("nwWhyCard")?.scrollIntoView(), 50);
  if (params.get("fw") === "1") setTimeout(() => document.getElementById("nwFwLine")?.scrollIntoView({ block: "center" }), 120);
  return () => { unsub(); clearInterval(reveal); };
}
