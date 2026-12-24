// Search (Ctrl K or the box in the header): PCs, problems, pages, dashboards, rooms, sites and
// a few actions, in one list. Opens in the focus window, so Esc and Back close it.
import { roomName, shortText, stateLabel, t } from "./i18n.js";
import { api, store } from "./store.js";
import { nav } from "./nav.js";
import { closeFocus, focusOpen, openFocus } from "./focus.js";

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const norm = (s) => String(s).toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g, "").replace(/ł/g, "l");
const MAX = 40;

async function items() {
  const out = [];
  const f = store.fleet;
  for (const m of f?.machines || []) {
    const issue = m.issues?.[0];
    out.push({ g: "pc", label: m.name, sub: `${roomName(m.room)} · ${m.model} · ${stateLabel(m.online === false ? "grey" : m.state, m)}${issue ? " · " + shortText(issue, m) : ""}`,
      href: `#/fleet?pc=${encodeURIComponent(m.name)}`, st: m.online === false || !m.paired ? "grey" : m.state, words: [m.room, roomName(m.room), m.model, ...(m.tags || [])] });
  }
  const pr = await api("/api/problems");
  for (const p of pr.ok ? pr.data.problems : []) {
    out.push({ g: "problem", label: `${p.pc}: ${t("s_" + p.code, p.issue || {})}`, sub: `${roomName(p.room)} · ${t("cat_" + p.category) || p.category}`,
      href: `#/problems?pc=${encodeURIComponent(p.pc)}`, st: p.severity, words: [p.code, p.category] });
  }
  for (const [id, r] of Object.entries(nav.routes)) {
    if (id === "welcome" || r.detail) continue;
    out.push({ g: "page", label: t(r.label), sub: t("in_" + id) !== "in_" + id ? t("in_" + id) : "", href: "#/" + id, words: [id] });
  }
  for (const d of store.dashboards?.mine || []) {
    out.push({ g: d.place === "sidebar" ? "cat" : "dash", label: d.name, sub: t(d.place === "sidebar" ? "myCategories" : "dashboards"),
      href: d.place === "sidebar" ? `#/cat?c=${encodeURIComponent(d.id)}` : `#/dashboards?d=${encodeURIComponent(d.id)}`, words: [] });
  }
  for (const d of store.dashboards?.presets || []) out.push({ g: "dash", label: t("db_" + d.id), sub: t("roBuiltin"), href: `#/dashboards?d=${encodeURIComponent(d.id)}`, words: [d.id] });
  for (const r of [...new Set((f?.machines || []).map((m) => m.room))]) out.push({ g: "room", label: roomName(r), sub: t("rooms"), href: `#/rooms?room=${encodeURIComponent(r)}`, words: [r] });
  for (const s of ["krk", "gdn", "wro", "ber"]) out.push({ g: "site", label: t("city_" + s), sub: t("sitesTitle"), href: `#/sites?id=${s}`, words: [s] });
  const act = [["acNewCat", "#/dashboards?edit=new&place=sidebar"], ["acImport", "#/templates?tab=io&sec=import"], ["acMgmt", "#/reports?view=mgmt"],
    ["acOutbox", "#/outbox"], ["acSwitch", "#/tests"], ["acWhyPc", "#/network?why=1"], ["acViewAs", "#/account"], ["acThresholds", "#/central?sec=thresholds"]];
  for (const [k, href] of act) out.push({ g: "action", label: t("sr_" + k), sub: t("srAction"), href, words: [] });
  return out;
}

function score(it, q) {
  const l = norm(it.label), s = norm(it.sub || ""), w = it.words.map(norm).join(" ");
  if (l === q) return 100;
  if (l.startsWith(q)) return 80;
  if (l.includes(q)) return 60;
  if (w.includes(q)) return 40;
  if (s.includes(q)) return 20;
  return q.split(/\s+/).every((p) => (l + " " + s + " " + w).includes(p)) ? 10 : 0;
}

export async function openSearch(initial = "") {
  if (focusOpen()) closeFocus();
  const all = await items();
  let sel = 0, shown = [];
  openFocus({
    title: t("srTitle"), sub: t("srSub"),
    mount(body) {
      body.innerHTML = `<div class="sr-box"><input id="srIn" type="search" autocomplete="off" spellcheck="false" placeholder="${t("srPh")}" value="${esc(initial)}" aria-label="${t("srTitle")}">
        <div class="mini sr-keys">${t("srKeys")}</div></div><div id="srList" class="sr-list" role="listbox"></div>`;
      const inp = body.querySelector("#srIn"), list = body.querySelector("#srList");
      const paint = () => {
        const q = norm(inp.value.trim());
        shown = q ? all.map((it) => [score(it, q), it]).filter(([s]) => s > 0).sort((a, b) => b[0] - a[0]).slice(0, MAX).map(([, it]) => it)
          : all.filter((it) => it.g === "action" || it.g === "page").slice(0, 16);
        sel = Math.min(sel, Math.max(0, shown.length - 1));
        let last = "";
        list.innerHTML = shown.length ? shown.map((it, i) => {
          const head = it.g !== last ? `<div class="sr-g">${t("srG_" + it.g)}</div>` : "";
          last = it.g;
          return `${head}<a class="sr-it ${i === sel ? "on" : ""}" role="option" aria-selected="${i === sel}" data-i="${i}" href="${it.href}">
            ${it.st ? `<span class="dot st-${it.st}"></span>` : ""}<b>${esc(it.label)}</b><span class="mini">${esc(it.sub || "")}</span></a>`;
        }).join("") : `<p class="empty">${t("srNone", { q: esc(inp.value.trim()) })}</p>`;
      };
      const go = (i) => { const it = shown[i]; if (!it) return; closeFocus(); setTimeout(() => { location.hash = it.href; }, 0); };
      inp.addEventListener("input", () => { sel = 0; paint(); });
      inp.addEventListener("keydown", (e) => {
        if (e.key === "ArrowDown") { sel = Math.min(shown.length - 1, sel + 1); paint(); e.preventDefault(); }
        else if (e.key === "ArrowUp") { sel = Math.max(0, sel - 1); paint(); e.preventDefault(); }
        else if (e.key === "Enter") { go(sel); e.preventDefault(); }
      });
      list.addEventListener("click", (e) => { const a = e.target.closest(".sr-it"); if (a) { e.preventDefault(); go(+a.dataset.i); } });
      paint();
      setTimeout(() => inp.focus(), 0);
    },
  });
}

export function installSearchKey() {
  if (installSearchKey.done) return;
  installSearchKey.done = true;
  window.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && (e.key === "k" || e.key === "K") && document.querySelector(".sidebar")) { e.preventDefault(); openSearch(); }
  });
}
