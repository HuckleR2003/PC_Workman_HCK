// Export to a file, names of built-in items, and where Duplicate leads. Import lives on the Templates page.
import { t } from "./i18n.js";
import { api } from "./store.js";

const PAGE_KEY = { overview: "overview", deepmonitor: "deepmonitor", problems: "problems" };

export function builtinName(kind, id) {
  if (kind === "tpl") return t("tpl_" + id);
  if (kind === "preset") return t("db_" + id);
  if (kind === "page") return t(PAGE_KEY[id] || id);
  return id;
}

// Duplicate always opens the editor with a copy: nothing is saved until Save, the original never changes.
export function dupHref(kind, id) {
  if (kind === "mine") return `#/dashboards?edit=new&dup=${encodeURIComponent(id)}`;
  if (kind === "preset") return `#/dashboards?edit=new&copy=${encodeURIComponent(id)}`;
  if (kind === "tpl") return `#/dashboards?edit=new&tpl=${encodeURIComponent(id)}`;
  return `#/dashboards?edit=new&page=${encodeURIComponent(id)}`;
}

export function stamp() {
  const d = new Date(), p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}_${p(d.getHours())}${p(d.getMinutes())}`;
}

export function download(text, name, type = "application/json") {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ids: your dashboards and categories ("all" for every one); builtin: [{kind, id}] copied as editable items.
export async function exportItems(ids, builtin = [], name = "") {
  const r = await api("/api/catalog/export", { ids, builtin: builtin.map((b) => ({ ...b, name: builtinName(b.kind, b.id) })) });
  if (!r.ok || !r.data.ok) return null;
  const text = JSON.stringify(r.data.file, null, 2);
  const slug = (name || (ids === "all" ? "all" : "export")).toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 30) || "export";
  download(text, `central_${slug}_${stamp()}.json`);
  window.__pcwLastExport = text;          // read by the self-test; a page script, never sent anywhere
  return r.data.file;
}
