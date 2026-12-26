// Help for people who are not admins: one sentence under every page title ("what this is
// for") and a small (?) next to the words that need explaining (normal, twins, ...).
import { t } from "./i18n.js";

const HIDE_KEY = "pcwc.intros";
export const CONCEPTS = ["norm", "twins", "hyst", "maint", "autorep", "learn", "score", "stale", "pair", "review", "viewer", "outbox", "sites", "inherit", "rooms_map", "trash", "shelf", "lcheck", "offline", "usermsg", "procs", "rulemode", "twostep", "arrange", "dvars"];

// which sentence a page gets: the route, or the route with its tab
export function introKey(hash = location.hash) {
  const [path, q = ""] = hash.replace(/^#\/?/, "").split("?");
  const p = new URLSearchParams(q);
  if (path === "fleet" && p.get("tab")) return "fleet_" + p.get("tab");
  if (path === "reports" && p.get("cfg")) return "reports_cfg";
  if (path === "reports" && p.get("view") === "mgmt") return "reports_mgmt";
  if (path === "templates" && p.get("tab") === "io") return "templates_io";
  if (path === "dashboards" && p.get("edit")) return "dashboards_edit";
  if (path === "dashboards" && p.get("d")) return "dashboards_one";
  if (path === "sites" && p.get("id")) return "sites_one";
  return path || "dashboard";
}

export function introHtml(hash) {
  if (localStorage.getItem(HIDE_KEY) === "off") return "";
  const k = "in_" + introKey(hash), txt = t(k);
  if (!txt || txt === k) return "";
  return `<span class="pi-ico" aria-hidden="true">i</span><span class="pi-txt">${txt}</span>
    <button class="pi-hide" id="introHide" title="${t("inHideTip")}">${t("inHide")}</button>`;
}

export function fillIntro() {
  const el = document.getElementById("pageIntro");
  if (!el) return;
  const h = introHtml(location.hash);
  el.hidden = !h;
  el.innerHTML = h;
  const b = document.getElementById("introHide");
  if (b) b.onclick = () => { localStorage.setItem(HIDE_KEY, "off"); fillIntro(); };
}
export const introsOn = () => localStorage.getItem(HIDE_KEY) !== "off";
export function setIntros(on) { localStorage.setItem(HIDE_KEY, on ? "on" : "off"); fillIntro(); }

// (?) next to a word: a button; the explanation opens in a small bubble
export const help = (c) => `<button type="button" class="help-q" data-help="${c}" aria-label="${t("hpWhat", { x: t("hp_" + c + "_t") })}">?</button>`;

let pop = null;
function close() { pop?.remove(); pop = null; }
export function installHelp() {
  if (installHelp.done) return;
  installHelp.done = true;
  document.addEventListener("click", (e) => {
    const b = e.target.closest?.(".help-q");
    if (!b) { if (pop && !e.target.closest(".help-pop")) close(); return; }
    e.preventDefault(); e.stopPropagation();
    const c = b.dataset.help;
    if (pop && pop.dataset.for === c) { close(); return; }
    close();
    pop = document.createElement("div");
    pop.className = "help-pop";
    pop.dataset.for = c;
    pop.setAttribute("role", "dialog");
    pop.innerHTML = `<b>${t("hp_" + c + "_t")}</b><p>${t("hp_" + c)}</p><button class="btn sm" type="button">${t("hpOk")}</button>`;
    document.body.appendChild(pop);
    const r = b.getBoundingClientRect(), w = Math.min(340, window.innerWidth - 24);
    pop.style.width = w + "px";
    pop.style.left = Math.max(12, Math.min(window.innerWidth - w - 12, r.left - 20)) + "px";
    const below = r.bottom + 8 + pop.offsetHeight < window.innerHeight;
    pop.style.top = (below ? r.bottom + 8 : Math.max(12, r.top - pop.offsetHeight - 8)) + "px";
    pop.querySelector("button").onclick = close;
    pop.querySelector("button").focus();
  }, true);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && pop) { close(); e.stopPropagation(); } }, true);
  window.addEventListener("hashchange", close);
}
