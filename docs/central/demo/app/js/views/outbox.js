// Outbox: what Central would send (support messages, e-mail notifications, reports), with a
// delivery status that moves on its own. Simulated: nothing leaves this computer.
import { roomName, t } from "../i18n.js";
import { api, store } from "../store.js";
import { esc, setActions, shell, updateBadges } from "../shell.js";
import { help } from "../help.js";
import { replace } from "../nav.js";
import { when } from "../when.js";
import { simBadge } from "../simbadge.js";

const STATES = ["all", "queued", "sending", "delivered", "failed", "held"];

// the head's report sent on its own: the same sentences as on the report page, in the language of this page
function repText(r) {
  const k = r.period === "week" ? "W" : "M";
  const diff = r.problems - r.prev_problems, same = Math.abs(diff) / Math.max(1, r.prev_problems) < 0.1;
  return `<p>${t("mgSum" + k, { ok: r.ok, n: r.pcs })}${r.avail != null ? " " + t("mgSumAvail", { p: r.avail }) : ""}
    ${t(same ? "mgCmpSame" + k : (diff > 0 ? "mgCmpMore" : "mgCmpLess") + k, { n: r.problems, was: r.prev_problems })}
    ${t("mgSumAct", { d: r.disks, r: r.replace })}</p>
    <p class="mini">${t("obAutoWhy")} ${r.room === "all" ? "" : roomName(r.room)} <a href="#/reports?view=mgmt&period=${r.period}&room=${r.room}">${t("obAutoOpen")} →</a></p>`;
}

export function outboxView(params) {
  const f = STATES.includes(params.get("f")) ? params.get("f") : "all";
  const open = params.get("m") || "";
  const content = shell("outbox", t("outboxTitle"), t("outboxTitle"));
  setActions(`${simBadge("mail", { compact: true })} ${help("outbox")}`, [
    { id: "obGuide", label: t("gdOpen"), kind: "ghost", run: () => (location.hash = "#/guides?g=mail") },
    { id: "obTest", label: t("obTestBtn"), run: () => {
      const el = document.getElementById("obTo"), box = el.closest(".card");
      el.scrollIntoView({ block: "center", behavior: "smooth" }); el.focus();
      box.classList.remove("flash"); void box.offsetWidth; box.classList.add("flash");
    } },
    { id: "obClear", label: t("obClear"), kind: "ghost", run: async () => { if (confirm(t("obClearAsk"))) { await api("/api/outbox/clear", {}); draw(); } } },
  ]);
  content.innerHTML = `<div class="outbox">
    <div class="card ob-safe"><b>${t("obSafeT")}</b><p class="mini">${t("obSafe")}</p></div>
    <div class="ob-grid"><div class="card"><div class="card-h"><h2>${t("obList")}</h2><span class="sub" id="obCount"></span></div>
      <div class="ob-filter" role="group" aria-label="${t("obFilter")}">${STATES.map((s) => `<button class="chip ${f === s ? "on" : ""}" data-f="${s}">${t("ob_" + s)} <span data-n="${s}"></span></button>`).join("")}</div>
      <div id="obRows" class="ob-rows"></div></div>
    <div class="card"><div class="card-h"><h2>${t("obSendT")}</h2></div>
      <form class="pad ob-send" id="obForm"><label>${t("obTo")}<input id="obTo" type="email" placeholder="admin@school.example" autocomplete="off"></label>
        <label>${t("obWhat")}<select id="obKind"><option value="test">${t("obK_test")}</option><option value="mgmt">${t("obK_mgmt")}</option><option value="report">${t("obK_report")}</option></select></label>
        <button class="btn primary" type="submit">${t("obSendBtn")}</button><div class="err" id="obErr" aria-live="polite"></div>
        <p class="mini">${t("obTry")}</p>
        <details class="ob-sims mini"><summary>${t("obSimsT")}</summary><p>${t("obSims")}</p>
          <ul>${["badlogin", "basicoff", "relay", "sender", "spam", "big", "busy", "tls", "timeout", "dns"].map((d) => `<li><code>admin@${d}.test</code></li>`).join("")}</ul></details></form>
      <div class="card-h"><h2>${t("obRules")}</h2></div><ul class="ob-rules mini">${["r1", "r2", "r3", "r4"].map((k) => `<li>${t("obRule_" + k)}</li>`).join("")}</ul></div></div></div>`;
  let alive = true, last = null;
  async function draw() {
    const r = await api("/api/outbox");
    if (!alive || !r.ok) return;
    last = r.data;
    const c = r.data.count;
    store.outboxAttention = c.failed + c.held;
    updateBadges();
    document.getElementById("obCount").textContent = t("obCountT", { n: r.data.items.length });
    STATES.forEach((s) => { const el = document.querySelector(`[data-n="${s}"]`); if (el) el.textContent = s === "all" ? r.data.items.length : c[s] || ""; });
    const rows = r.data.items.filter((i) => f === "all" || i.status === f);
    document.getElementById("obRows").innerHTML = rows.length ? rows.map((i) => `
      <details class="ob-it st-${i.status}" ${i.id === open ? "open" : ""} data-m="${i.id}"><summary>
        <span class="ob-st ${i.status}">${t("ob_" + i.status)}</span><b>${esc(i.meta?.report ? t("obAutoRep_" + i.meta.report.period) : i.meta?.digest ? t("obDigest", { n: i.meta.n }) : i.meta?.pc ? `${i.meta.pc}: ${t("pn_" + i.meta.code)}` : i.subject)}</b>
        <span class="mini">${t("obK_" + i.kind)} · ${i.to.map((x) => esc(x === "support" ? t("obSupport") : x)).join(", ")} · ${when(i.created)}</span></summary>
        <div class="ob-body">${i.summary ? `<p>${esc(i.summary)}</p>` : ""}${i.meta?.report ? repText(i.meta.report) : ""}
          ${i.meta?.digest ? `<p class="mini">${t("obDigestWhy")}</p><ul class="ob-dig">${i.meta.digest.map((d) => `<li><span class="sw ${d.severity === "crit" ? "crit" : "warn"}"></span><b>${esc(d.pc)}</b> ${esc(roomName(d.room))} · ${t("pn_" + d.code)}</li>`).join("")}</ul>` : ""}
          <ol class="ob-steps">${i.steps.map((s) => `<li class="${s.step}"><b>${t("ob_" + s.step)}</b> <span class="mini">${new Date(s.at * 1000).toLocaleTimeString()}</span></li>`).join("")}</ol>
          ${i.reason ? `<p class="ob-why">${t("obWhy_" + i.reason)}</p>` : ""}
          ${i.status === "failed" && i.retry ? `<div class="ob-fix"><b>${t("obFixT")}</b> ${t("obFix_" + i.reason)}${i.temporary ? ` <span class="pst back">${t("obTemp")}</span>` : ""}
            ${i.server ? `<div class="mini">${t("obServer")} <code class="ob-srv">${esc(i.server)}</code></div>` : ""}</div>` : ""}
          <p class="mini">${t("obSize", { kb: i.size_kb })}${i.tries.length > 1 ? " · " + t("obTries", { n: i.tries.length }) : ""}</p>
          ${i.status === "failed" && i.retry ? `<button class="btn sm" data-retry="${i.id}">${t("obRetry")}</button>` : ""}</div></details>`).join("")
      : `<p class="empty pad">${f === "all" ? t("obEmpty") : t("obEmptyF")}</p>`;
    document.querySelectorAll("[data-retry]").forEach((b) => (b.onclick = async () => { await api("/api/outbox/retry", { id: b.dataset.retry }); draw(); }));
  }
  document.querySelectorAll("[data-f]").forEach((b) => (b.onclick = () => replace(`#/outbox${b.dataset.f === "all" ? "" : "?f=" + b.dataset.f}`)));
  document.getElementById("obForm").onsubmit = async (e) => {
    e.preventDefault();
    const to = document.getElementById("obTo").value.trim(), kind = document.getElementById("obKind").value, err = document.getElementById("obErr");
    if (!to) { err.textContent = t("obNeedTo"); return; }
    const r = await api("/api/outbox/send", { kind, to: [to], subject: t("obSubj_" + kind), summary: t("obSum_" + kind) });
    err.textContent = r.ok ? "" : t("obErr_" + (r.data.error || "x"));
    if (r.ok) { document.getElementById("obTo").value = ""; draw(); }
  };
  draw();
  const timer = setInterval(() => { if (last && last.items.some((i) => i.status === "queued" || i.status === "sending")) draw(); }, 1000);
  return () => { alive = false; clearInterval(timer); };
}
