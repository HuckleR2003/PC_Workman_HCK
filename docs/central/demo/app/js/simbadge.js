// One badge for every feature that is simulated in the demo, read from the status registry
// (features.json, the same file the website reads). Clicking it says why, what the real side needs,
// which tests cover it, and starts the configuration guide when there is one.
import { lang, t } from "./i18n.js";
import { api } from "./store.js";
import { esc } from "./shell.js";

let REG = null;
let loading = null;

export function loadFeatures() {
  if (REG) return Promise.resolve(REG);
  return (loading ||= api("/api/features").then((r) => (REG = r.ok ? r.data : null)));
}

export const feature = (id) => REG?.features.find((f) => f.id === id) || null;
export const features = () => REG?.features || [];
// the full sentence (popover, tooltips, website) or the short chip text
export const statusLabel = (s) => (REG?.statuses[s] ? REG.statuses[s][lang()] || REG.statuses[s].en : s);
export const statusShort = (s) => { const x = REG?.statuses[s]?.short; return x ? x[lang()] || x.en : statusLabel(s); };
export const txt = (o) => (o ? o[lang()] || o.en : "");

// The badge itself. compact: only "Simulation" on the chip, the full sentence in its tooltip.
export function simBadge(id, opts = {}) {
  const f = feature(id);
  if (!f || f.status === "built") return "";
  const full = t("simBadge", { needs: txt(f.needs) });
  return `<button type="button" class="simb ${opts.compact ? "compact" : ""} ${opts.cls || ""}" data-sim="${id}" aria-haspopup="dialog"
    title="${esc(full)}"><span class="simb-dot" aria-hidden="true"></span><span>${esc(opts.compact ? t("simShort") : full)}</span></button>`;
}

// A short "why" under a card, with the badge: for places where a single chip is not enough.
export function simNote(id) {
  const f = feature(id);
  if (!f || f.status === "built") return "";
  return `<div class="simrow">${simBadge(id)}<span class="mini">${esc(txt(f.why))}</span></div>`;
}

function popHtml(f) {
  const tests = f.tests.length;
  return `<div class="simpop-h"><b>${esc(txt(f.name))}</b><button type="button" class="icon-x" data-simclose aria-label="${t("simClose")}">×</button></div>
    <span class="simpop-st st-${f.status}">${esc(statusShort(f.status))}</span>
    <p class="simpop-full">${esc(statusLabel(f.status))}</p>
    <p>${esc(txt(f.why))}</p>
    <p class="mini"><b>${t("simNeeds")}</b> ${esc(txt(f.needs))}</p>
    <p class="mini">${t("simTests", { n: tests })}${f.real?.length ? " · " + t("simReal", { n: f.real.length }) : ""}</p>
    <div class="simpop-a">${f.guide ? `<a class="btn sm primary" href="#/guides?g=${f.guide}">${t("gdStart")}</a>` : ""}
      <a class="btn sm ghost" href="#/guides">${t("gdAll")}</a></div>`;
}

function closePop() {
  document.querySelector(".simpop")?.remove();
  document.querySelectorAll(".simb[aria-expanded]").forEach((b) => b.removeAttribute("aria-expanded"));
}

function openPop(btn) {
  const f = feature(btn.dataset.sim);
  if (!f) return;
  closePop();
  const pop = document.createElement("div");
  pop.className = "simpop";
  pop.setAttribute("role", "dialog");
  pop.setAttribute("aria-label", txt(f.name));
  pop.innerHTML = popHtml(f);
  document.body.appendChild(pop);
  btn.setAttribute("aria-expanded", "true");
  const r = btn.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
  const left = Math.max(8, Math.min(window.innerWidth - w - 8, r.left));
  const top = r.bottom + 6 + h > window.innerHeight - 8 ? Math.max(8, r.top - h - 6) : r.bottom + 6;
  pop.style.left = left + "px";
  pop.style.top = top + "px";
  pop.querySelector("a, button")?.focus();
}

document.addEventListener("click", (e) => {
  const b = e.target.closest(".simb");
  if (b) { e.preventDefault(); e.stopPropagation(); b.getAttribute("aria-expanded") ? closePop() : openPop(b); return; }
  if (e.target.closest("[data-simclose]") || (!e.target.closest(".simpop") && document.querySelector(".simpop"))) closePop();
}, true);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closePop(); });
window.addEventListener("hashchange", closePop);
