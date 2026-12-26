// CSV the way a spreadsheet opens it: UTF-8 with a BOM, ";" for Polish Excel and "," for English,
// and a text cell that starts like a formula gets a leading ' so a spreadsheet never runs it.
// Built in the page from what the table shows; saved by the browser. Nothing goes over the network.
import { lang, t } from "./i18n.js";
import { store } from "./store.js";

export function toCsv(header, rows, language = lang()) {
  const sep = language === "pl" ? ";" : ",";
  const cell = (v) => {
    if (v == null) return "";
    if (typeof v === "number") return language === "pl" ? String(v).replace(".", ",") : String(v);
    let s = String(v).replace(/\r?\n/g, " ");
    if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
    return /["\n;,]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  return "\uFEFF" + [header, ...rows].map((r) => r.map(cell).join(sep)).join("\r\n") + "\r\n";
}

export function stamp(d = new Date()) {
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}_${p(d.getHours())}${p(d.getMinutes())}`;
}

// Every CSV saved from Central ends with one line naming who the licence belongs to.
export function licenceLine() {
  const org = store.status?.licence?.organisation;
  return org ? t("licensedTo", { org }) + " · PC Workman Central" : "";
}

export function download(name, text, { footer = true, type = "text/csv;charset=utf-8" } = {}) {
  if (footer && name.endsWith(".csv") && licenceLine()) text += licenceLine() + "\r\n";
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

// The address of this page as Central serves it (127.0.0.1): copy it, or open it in the system browser.
export function pageLink(route, query, live) {
  return `${live || location.origin + location.pathname}#/${route}${query ? "?" + query : ""}`;
}

export async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch (e) { /* fall through */ }
  const ta = Object.assign(document.createElement("textarea"), { value: text });
  ta.style.position = "fixed"; ta.style.opacity = "0";
  document.body.appendChild(ta); ta.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
  ta.remove();
  return ok;
}
