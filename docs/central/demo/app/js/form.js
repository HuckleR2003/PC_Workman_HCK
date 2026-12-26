// Settings forms drawn from the server's schema: one field per rule, labels and hints from i18n
// (cf_<section>_<key>, ch_..., co_..._<value>, cu_... for the unit). Used by Central settings,
// the first configuration and the Network page, so a setting looks the same everywhere.
import { has, t } from "./i18n.js";
import { api, setConfig, store } from "./store.js";
import { esc } from "./shell.js";

const id = (section, key) => `f_${section}_${key}`;

export function fieldHtml(section, key, value, opts = {}) {
  const rule = store.config.schema[section][key];
  const label = t(`cf_${section}_${key}`);
  const hint = opts.hint ?? (has(`ch_${section}_${key}`) ? t(`ch_${section}_${key}`, { kb: store.config.kb_per_pc_day }) : "");
  const unit = has(`cu_${section}_${key}`) ? `<span class="unit">${t(`cu_${section}_${key}`)}</span>` : "";
  const f = id(section, key);
  let ctl = "";
  if (rule.type === "bool") {
    ctl = `<label class="tgl"><input type="checkbox" id="${f}" data-f="${section}.${key}" ${value ? "checked" : ""}><span></span></label>`;
  } else if (rule.type === "choice") {
    const opt = (v) => {
      const planned = rule.planned.includes(v);
      const text = key === "days" ? t("co_retention_days", { n: v }) : t(`co_${section}_${key}_${v}`);
      return `<option value="${v}" ${String(value) === v ? "selected" : ""} ${planned ? "disabled" : ""}>${text}${planned ? ` (${t("cfPlanned")})` : ""}</option>`;
    };
    ctl = `<select id="${f}" data-f="${section}.${key}">${rule.choices.map(opt).join("")}</select>`;
  } else if (rule.type === "int") {
    ctl = `<span class="num-in"><input type="number" id="${f}" data-f="${section}.${key}" min="${rule.min}" max="${rule.max}" step="1" value="${esc(value)}">${unit}</span>`;
  } else {
    ctl = `<input type="text" id="${f}" data-f="${section}.${key}" maxlength="${rule.max}" value="${esc(value ?? "")}" ${opts.placeholder ? `placeholder="${esc(opts.placeholder)}"` : ""}>`;
  }
  return `<div class="cf-row" data-search="${esc((label + " " + hint).toLowerCase())}" data-row="${section}.${key}">
    <div class="cf-l"><label for="${f}">${label}</label>${hint ? `<span>${hint}</span>` : ""}</div>
    <div class="cf-c">${ctl}<div class="cf-err" id="${f}_e" role="alert"></div></div></div>`;
}

// The values of one section as they are in the form now (only the fields drawn).
export function readSection(root, section) {
  const out = {};
  root.querySelectorAll(`[data-f^="${section}."]`).forEach((el) => {
    const key = el.dataset.f.split(".")[1];
    const rule = store.config.schema[section]?.[key];
    if (!rule) return;
    out[key] = rule.type === "bool" ? el.checked : rule.type === "int" ? (el.value === "" ? "" : Number(el.value)) : el.value;
  });
  return out;
}

export function errorText(section, key, code) {
  const rule = store.config.schema[section]?.[key] || {};
  return t("ce_" + code, { min: rule.min, max: rule.max });
}

export function showErrors(root, section, fields) {
  root.querySelectorAll(`[id^="f_${section}_"][id$="_e"]`).forEach((e) => (e.textContent = ""));
  root.querySelectorAll(".cf-row.bad").forEach((r) => r.classList.remove("bad"));
  for (const [key, code] of Object.entries(fields || {})) {
    const e = root.querySelector(`#${id(section, key.split(".")[0])}_e`);
    if (e) { e.textContent = errorText(section, key, code); e.closest(".cf-row")?.classList.add("bad"); }
  }
}

// Save (or only check, dryRun) one section. Returns the server's answer; on success the store is updated.
export async function saveSection(section, values, dryRun = false) {
  const r = await api("/api/config/update", { section, values, dry_run: dryRun });
  if (r.data.config && !dryRun) setConfig(r.data.config);
  return r.data;
}

export async function resetSection(section) {
  const r = await api("/api/config/reset", { section });
  if (r.data.config) setConfig(r.data.config);
  return r.data;
}

// The station list: file or pasted text, preview first, then import. `done()` after a save.
export function stationImport(el, done) {
  el.innerHTML = `<div class="imp"><b>${t("csvTitle")}</b><p class="mini">${t("imHint")}</p>
    <div class="imp-row"><label class="btn sm"><input type="file" id="impFile" accept=".csv,.txt,text/csv,text/plain" hidden>${t("csvFile")}</label>
      <button class="btn sm" id="impSample">${t("csvSample")}</button></div>
    <textarea id="impText" rows="4" placeholder="${t("csvPaste")}\nPC-01;lab1;1"></textarea>
    <div class="imp-row"><button class="btn sm" id="impPrev">${t("csvPreview")}</button></div>
    <div id="impOut" aria-live="polite"></div></div>`;
  const q = (s) => el.querySelector(s);
  q("#impFile").onchange = () => {
    const f = q("#impFile").files[0];
    if (!f) return;
    if (f.size > 64 * 1024) { q("#impOut").innerHTML = `<p class="err">${t("ce_too_big")}</p>`; return; }
    const rd = new FileReader();
    rd.onload = () => { q("#impText").value = String(rd.result); q("#impPrev").click(); };
    rd.readAsText(f);
  };
  q("#impSample").onclick = async () => {
    const { download } = await import("./csv.js");
    download("stations-sample.csv", "\ufeffname;room;seat\nPC-01;lab1;1\nPC-02;lab1;2\nLIB-01;library;1\n", { footer: false });
  };
  q("#impPrev").onclick = async () => {
    const text = q("#impText").value;
    const r = await api("/api/config/stations_preview", { text });
    const out = q("#impOut");
    if (!r.ok) { out.innerHTML = `<p class="err">${t("ce_" + (r.data.error || "bad_body"))}</p>`; return; }
    const d = r.data;
    out.innerHTML = `<div class="imp-res"><b>${t("csvRes", { n: d.stations.length, r: d.rooms.length })}</b>
      ${d.new_rooms.length ? `<span>${t("csvNew", { list: d.new_rooms.map(esc).join(", ") })}</span>` : ""}
      ${d.errors.map((e) => `<span class="err">${t("csvErr", { line: e.line, err: t("ce_" + e.error) })}</span>`).join("")}
      ${d.error_count ? `<label class="mini"><input type="checkbox" id="impSkip"> ${t("csvSkip")}</label>` : ""}
      <button class="btn sm primary" id="impGo" ${d.stations.length ? "" : "disabled"}>${t("csvImport")}</button><span class="cf-err" id="impErr"></span></div>`;
    q("#impGo").onclick = async () => {
      const skip = !!q("#impSkip")?.checked;
      const res = await saveSection("rooms", { stations: text, skip_bad_lines: skip });
      if (!res.ok) { q("#impErr").textContent = t("ce_" + Object.values(res.fields || { x: "bad_body" })[0]); return; }
      out.innerHTML = `<p class="ok-line">${t("csvDone", { n: store.config.values.rooms.stations.length })}</p>`;
      done?.();
    };
  };
}
