// Wall display: a calm screen for a staff room or a server room. Room and PC states only, no problem
// text, no buttons that change anything. It keeps working while Central is locked (starting it locks
// the console first), and it asks the server for nothing but the states (/api/wall).
import { roomName, t } from "../i18n.js";
import { api } from "../store.js";
import { esc, logo } from "../shell.js";
import { rotator } from "../rotate.js";
import { lessonText } from "../lessons.js";

const STATE = ["ok", "warn", "crit", "grey"];

export function wallView(params) {
  const app = document.getElementById("app");
  const room = params.get("room") || "", names = params.get("names");
  // one room at a time (a big screen in a corridor): ?rotate=20 or the button; the rooms take turns
  let one = Number(params.get("rotate")) > 0, step = 0, last = null, rot = null;
  let calm = params.get("calm") === "1";
  // the staff-room screen: per room only "ready for lessons", the next lesson and whether someone is on it
  let staff = params.get("staff") === "1";     // one at a time: only rooms with something amber or red (all of them when none has)
  const secs = Math.min(120, Math.max(5, Number(params.get("rotate")) || 20));
  app.innerHTML = `<div class="wall" id="wall"><header class="wl-h">${logo(30)}<div><b id="wlPlace"></b><small>${t("wlSub")}</small></div>
      <span class="wl-fresh" id="wlFresh"></span><b class="wl-clock num" id="wlClock"></b>
      <button class="wl-exit" id="wlStaff" aria-pressed="${staff}" title="${t("wlStaffT")}">${t("wlStaff")}</button>
      <button class="wl-exit" id="wlOne" aria-pressed="${one}" title="${t("wlOneT")}">${t("wlOne")}</button>
      <button class="wl-exit" id="wlCalm" aria-pressed="${calm}" title="${t("wlCalmT")}" ${one ? "" : "hidden"}>${t("slideCalm")}</button>
      <button class="wl-exit" id="wlExit" title="${t("wlExitT")}">${t("wlExit")}</button></header>
    <main class="wl-rooms" id="wlRooms"><p class="wl-wait">${t("wlLoading")}</p></main>
    <footer class="wl-f">${STATE.map((s) => `<span><i class="wl-k ${s}"></i>${t("wlState_" + s)}</span>`).join("")}<span class="wl-ro">${t("wlReadOnly")}</span></footer></div>`;
  let got = 0, timer = null, clock = null;
  const draw = (d) => {
    last = d;
    document.getElementById("wlPlace").textContent = d.place;
    const box = document.getElementById("wlRooms");
    const busy = d.rooms.filter((r) => r.warn || r.crit), pool = calm && busy.length ? busy : d.rooms;
    const rooms = one && pool.length > 1 ? [pool[step % pool.length]] : one && pool.length ? pool : d.rooms;
    box.style.setProperty("--wl-cols", Math.min(rooms.length, 3));
    box.classList.toggle("wl-staff", staff);
    if (staff) {
      box.innerHTML = rooms.map((r) => {
        const all = r.ready != null && r.ready === r.total, none = !r.total;
        const cls = none ? "grey" : all ? "ok" : r.ready >= r.total * 0.8 ? "warn" : "crit";
        return `<section class="wl-room wl-sr ${cls}"><b class="wl-sr-name">${esc(roomName(r.id))}</b>
          <div class="wl-sr-big">${none ? t("wlSrEmpty") : all ? t("wlSrAll") : t("wlSrReady", { r: r.ready, n: r.total })}</div>
          <div class="wl-sr-l">${r.maint ? t("rdMaint") + " · " : ""}${lessonText(r.lesson)}</div>
          ${!all && !none ? `<div class="wl-sr-note">${r.taken ? t("wlSrTaken") : t("wlSrSeen")}</div>` : ""}</section>`;
      }).join("") || `<p class="wl-wait">${t("wlEmpty")}</p>`;
      box.style.removeProperty("--wl-tile");
      return;
    }
    box.innerHTML = rooms.map((r) => {
      const tiles = d.tiles.filter((x) => x.room === r.id);
      const ready = r.ready == null ? "" : t("wlReady", { r: r.ready, n: r.total });
      return `<section class="wl-room"><div class="wl-rh"><b>${esc(roomName(r.id))}</b><span class="${r.ready === r.total ? "wl-good" : ""}">${ready}</span>
          <span class="wl-cnt">${STATE.filter((s) => r[s]).map((s) => `<i class="wl-k ${s}"></i>${r[s]}`).join(" ")}</span></div>
        <div class="wl-grid">${tiles.map((x) => `<div class="wl-t ${x.state}" title="${esc(x.name || x.seat)}: ${t("wlState_" + x.state)}"><span>${esc(x.name ? x.name.replace(/^PC-/, "") : x.seat)}</span></div>`).join("")}</div></section>`;
    }).join("") || `<p class="wl-wait">${t("wlEmpty")}</p>`;
    fit();
  };
  // The tiles grow to fill the screen: the largest size at which every room fits without scrolling.
  function fit() {
    const box = document.getElementById("wlRooms");
    if (!box || staff) return;
    const rooms = [...box.querySelectorAll(".wl-room")];
    if (!rooms.length) return;
    const cols = Math.min(rooms.length, 3), rows = Math.ceil(rooms.length / cols), gap = 18, tg = 10;
    const W = (box.clientWidth - gap * (cols - 1)) / cols - 34, H = (box.clientHeight - gap * (rows - 1)) / rows - 34 - 44;
    const most = Math.max(...rooms.map((r) => r.querySelectorAll(".wl-t").length));
    let best = 40;
    for (let sz = 220; sz >= 40; sz -= 2) {
      const per = Math.max(1, Math.floor((W + tg) / (sz + tg)));
      if (Math.ceil(most / per) * (sz / 1.15 + tg) <= H) { best = sz; break; }
    }
    box.style.setProperty("--wl-tile", best + "px");
  }
  const onResize = () => fit();
  window.addEventListener("resize", onResize);
  const load = async () => {
    const r = await api(`/api/wall?${new URLSearchParams({ ...(room ? { room } : {}), ...(names ? { names } : {}) })}`);
    if (!document.getElementById("wall")) return;
    if (r.ok) { got = Date.now(); draw(r.data); }
    else if (!got) document.getElementById("wlRooms").innerHTML = `<p class="wl-wait">${t(r.data?.error === "licence_required" ? "wlNoLicence" : "wlNoData")}</p>`;
  };
  const tick = () => {
    const c = document.getElementById("wlClock"), f = document.getElementById("wlFresh");
    if (!c) return;
    c.textContent = new Date().toLocaleTimeString(document.documentElement.lang || "en", { hour: "2-digit", minute: "2-digit" });
    const age = got ? Math.round((Date.now() - got) / 1000) : null;
    f.textContent = age == null ? "" : t("frAge", { s: age });
    f.classList.toggle("fr-old", age != null && age > 30);
  };
  load(); tick();
  timer = setInterval(load, 5000);
  clock = setInterval(tick, 1000);
  document.getElementById("wlExit").onclick = () => { location.hash = "#/dashboard"; };   // locked: the lock card asks to unlock
  const setOne = (on) => {
    one = on;
    document.getElementById("wlOne").setAttribute("aria-pressed", String(on));
    document.getElementById("wlCalm").hidden = !on;
    rot?.stop(); rot = null;
    if (on) rot = rotator({ host: document.getElementById("wall"), seconds: secs, next: () => { step++; if (last) draw(last); } });
    if (last) draw(last);
  };
  document.getElementById("wlOne").onclick = () => setOne(!one);
  document.getElementById("wlStaff").onclick = (e) => { staff = !staff; e.currentTarget.setAttribute("aria-pressed", String(staff)); if (last) draw(last); };
  document.getElementById("wlCalm").onclick = (e) => { calm = !calm; e.currentTarget.setAttribute("aria-pressed", String(calm)); if (last) draw(last); };
  if (one) setOne(true);
  return () => { clearInterval(timer); clearInterval(clock); rot?.stop(); window.removeEventListener("resize", onResize); };
}
