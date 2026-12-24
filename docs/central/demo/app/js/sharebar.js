// One row under a page's filters: saved views, CSV, copy link, open in the browser, save this view.
// The address holds the whole view (filters, sort, columns, PC, range), so a link or a saved view
// opens exactly what was on screen.
import { t } from "./i18n.js";
import { api, store } from "./store.js";
import { esc } from "./shell.js";
import { copyText, download, pageLink } from "./csv.js";

let views = null;

export async function loadViews() {
  const r = await api("/api/views");
  if (r.ok) views = r.data.views;
  return views || [];
}

// route: "fleet" | "pc"; query(): the current address after "?"; csv(): {name, text}
export function shareBar(el, { route, query, csv }) {
  const inWindow = !!store.win && store.status?.ui?.windows !== "browser";
  el.innerHTML = `
    <div class="share">
      <span class="mini">${t("svTitle")}</span><span class="sv-list" id="svList"></span>
      <div class="share-acts">
        <button class="btn sm" id="shCsv" title="${t("csvHint")}">${t("csvBtn")}</button>
        <button class="btn sm" id="shCopy" title="${t("linkHint")}">${t("linkBtn")}</button>
        ${inWindow ? `<button class="btn sm" id="shBrowser" title="${t("browserHint")}">${t("browserBtn")}</button>` : ""}
        <button class="btn sm primary" id="shSave">${t("svSave")}</button>
      </div>
    </div>
    <form class="sv-form" id="svForm" hidden>
      <label for="svName">${t("svName")}</label>
      <input id="svName" maxlength="40" placeholder="${t("svNamePh")}" autocomplete="off">
      <button class="btn sm primary" type="submit">${t("svSaveIt")}</button>
      <button class="btn sm" type="button" id="svCancel">${t("bCancel")}</button>
      <span class="sv-err" id="svErr" role="alert"></span>
    </form>
    <div class="share-msg" id="shMsg" role="status"></div>`;
  const $ = (id) => el.querySelector("#" + id);
  const say = (txt) => { const m = $("shMsg"); m.textContent = txt; m.classList.add("on"); clearTimeout(say.t); say.t = setTimeout(() => m.classList.remove("on"), 4500); };

  function drawList() {
    const list = views || [];
    const here = `${route}?${query()}`;
    $("svList").innerHTML = list.length
      ? list.map((v) => `<span class="chip sv ${`${v.route}?${v.query}` === here ? "on" : ""}"><a href="#/${v.route}${v.query ? "?" + esc(v.query) : ""}" title="${t(v.route === "pc" ? "fullView" : "fleetCenter")}">${esc(v.name)}</a><button type="button" data-del="${v.id}" aria-label="${t("svDelete", { name: esc(v.name) })}" title="${t("svDelete", { name: esc(v.name) })}">✕</button></span>`).join("")
      : `<span class="mini sv-none">${t("svNone")}</span>`;
    $("svList").querySelectorAll("[data-del]").forEach((b) => (b.onclick = async () => {
      const r = await api("/api/views/delete", { id: b.dataset.del });
      if (r.ok) { views = r.data.views; drawList(); say(t("svDeleted")); }
    }));
  }

  $("shCsv").onclick = () => { const c = csv(); download(c.name, c.text); say(t("csvSaved", { name: c.name })); };
  $("shCopy").onclick = async () => {
    const link = pageLink(route, query(), store.status?.live_url);
    el.dataset.link = link;
    say((await copyText(link)) ? t("linkCopied") : t("linkShow", { link }));
  };
  if ($("shBrowser")) $("shBrowser").onclick = async () => {
    const r = await api("/api/ui/browser", { route, query: query() });
    say(r.ok ? t("browserOpened") : t("prErr_net"));
  };
  $("shSave").onclick = () => { $("svForm").hidden = false; $("svErr").textContent = ""; $("svName").focus(); };
  $("svCancel").onclick = () => { $("svForm").hidden = true; };
  $("svForm").onsubmit = async (e) => {
    e.preventDefault();
    const r = await api("/api/views/save", { name: $("svName").value, route, query: query() });
    if (!r.ok) { $("svErr").textContent = t("svErr_" + (r.data.error || "net")); return; }
    views = r.data.views; $("svForm").hidden = true; $("svName").value = ""; drawList(); say(t("svSaved"));
  };
  $("svName").onkeydown = (e) => { if (e.key === "Escape") $("svForm").hidden = true; };

  if (views) drawList(); else loadViews().then(drawList);
  return { refresh: drawList };
}
