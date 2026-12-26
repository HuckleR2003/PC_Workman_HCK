// Threshold preview: while the fleet thresholds are being changed, and before they are saved, replay the last
// 30 days of history with the saved values and with the new ones: problems, mails, and what would be missed.
import { t } from "./i18n.js";
import { api } from "./store.js";
import { esc } from "./shell.js";

const KEYS = ["temp_over_norm", "disk_warn", "disk_crit", "uptime_days", "unexpected_restart"];
const RULES = ["disk", "temp", "uptime", "restart"];

const day = (s) => new Date(s * 1000).toLocaleDateString(document.documentElement.lang || "en", { day: "numeric", month: "short" });
const delta = (a, b) => (b === a ? `<span class="tp-same">${t("tpSame")}</span>` : `<span class="${b < a ? "tp-less" : "tp-more"}">${b > a ? "+" : ""}${b - a}</span>`);

// the changed values only; null when nothing differs from what is saved
export function changedValues(read, saved) {
  const out = {};
  for (const k of KEYS) if (k in read && read[k] !== "" && read[k] !== saved[k]) out[k] = read[k];
  return Object.keys(out).length ? out : null;
}

export function previewHtml(d) {
  const row = (label, a, b) => `<tr><td>${label}</td><td class="num">${a}</td><td class="num"><b>${b}</b></td><td class="num">${delta(a, b)}</td></tr>`;
  const list = (rows, n, key) => (n ? `<div class="tp-list ${key}"><b>${t(key === "missed" ? "tpMissed" : "tpAdded", { n })}</b><ul>${rows.map((p) =>
    `<li><a href="#/pc?name=${encodeURIComponent(p.pc)}">${esc(p.pc)}</a> · ${t("tpRule_" + p.rule)} · ${day(p.start)}${p.level === "crit" ? ` · <span class="pillst crit">${t("stCrit")}</span>` : ""}</li>`).join("")}${n > rows.length ? `<li class="mini">${t("rdMore", { n: n - rows.length })}</li>` : ""}</ul></div>` : "");
  const mails = d.email ? t("tpMails_" + d.min_state) : t("tpMailsOff");
  return `<div class="tp-h"><b>${t("tpTitle")}</b><span class="mini">${t("tpSub", { days: d.days, n: d.pcs })}</span></div>
    <table class="tbl tp-tbl"><thead><tr><th></th><th class="num">${t("tpNow")}</th><th class="num">${t("tpAfter")}</th><th class="num">${t("tpDiff")}</th></tr></thead><tbody>
      ${row(t("tpProblems"), d.current.problems, d.proposed.problems)}
      ${RULES.map((r) => row(`<span class="tp-in">${t("tpRule_" + r)}</span>`, d.current.by[r], d.proposed.by[r])).join("")}
      ${row(t("tpCrit"), d.current.crit, d.proposed.crit)}
      ${row(mails, d.current.mails, d.proposed.mails)}
    </tbody></table>
    ${d.missed_n || d.added_n ? list(d.missed, d.missed_n, "missed") + list(d.added, d.added_n, "added") : `<p class="mini tp-ok">${t("tpNoChange")}</p>`}
    <p class="mini tp-note">${t("tpNote")}</p>`;
}

// Hooks the preview to the alerts form: redrawn a moment after each change, hidden while nothing differs.
export function mountPreview(section, box, readValues, saved) {
  let timer = null, seq = 0;
  const run = async () => {
    const vals = changedValues(readValues(), saved());
    if (!vals) { box.hidden = true; box.innerHTML = ""; return; }
    const my = ++seq;
    box.hidden = false;
    if (!box.innerHTML) box.innerHTML = `<p class="mini">${t("tpLoading")}</p>`;
    const r = await api("/api/thresholds/preview", { values: vals });
    if (my !== seq) return;
    box.innerHTML = r.ok ? previewHtml(r.data)
      : `<p class="mini tp-err">${r.data?.fields ? [...new Set(Object.values(r.data.fields).map((c) => (c === "crit_below_warn" ? t("ce_crit_below_warn") : t("tpErrRange"))))].join(" ") : t("tpErr")}</p>`;
  };
  const kick = () => { clearTimeout(timer); timer = setTimeout(run, 450); };
  section.addEventListener("input", (e) => { if (e.target.closest('[data-f^="alerts."]')) kick(); });
  section.addEventListener("change", (e) => { if (e.target.closest('[data-f^="alerts."]')) kick(); });
  return { refresh: run, clear: () => { seq++; box.hidden = true; box.innerHTML = ""; } };
}
