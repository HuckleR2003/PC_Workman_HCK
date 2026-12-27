// Messages from the people at the PCs: a short note written in PC Workman on a fleet PC, with that
// PC's state at the moment it was sent. Simulated: messages arrive from the demo, replies stay here.
import { roomName, t } from "../i18n.js";
import { api, onFleet, startPolling, store } from "../store.js";
import { esc, setActions, shell, updateBadges } from "../shell.js";
import { help } from "../help.js";
import { replace } from "../nav.js";
import { when } from "../when.js";

const FILTERS = ["open", "new", "answered", "closed", "all"];

export function messagesView(params) {
  const f = FILTERS.includes(params.get("f")) ? params.get("f") : "open";
  let open = Number(params.get("m")) || 0;
  const content = shell("messages", t("umTitle"), t("umTitle"));
  const viewer = store.status?.acting?.role === "viewer";        // a caretaker answers the messages of their rooms
  setActions(`<span class="ro-chip">${t("simulated")}</span> ${help("usermsg")}`, viewer ? [] : [
    { id: "umSim", label: t("umSim"), run: async () => { const r = await api("/api/messages/simulate", {}); if (r.ok) { open = r.data.messages[0].id; draw(r.data); } else if (r.data?.error === "limited") { draw(r.data); document.getElementById("umCount").textContent = t("umLimited", { n: r.data.per_pc_hour }); } } },
  ]);
  content.innerHTML = `<div class="um">
    <div class="card um-how"><b>${t("umHowT")}</b><p class="mini">${t("umHow")}</p></div>
    <div class="um-grid"><div class="card"><div class="card-h"><h2>${t("umList")}</h2><span class="sub" id="umCount"></span></div>
      <div class="ob-filter" role="group" aria-label="${t("umFilter")}">${FILTERS.map((s) => `<button class="chip ${f === s ? "on" : ""}" data-f="${s}">${t("umF_" + s)} <span data-n="${s}"></span></button>`).join("")}</div>
      <div id="umRows" class="um-rows"></div></div>
      <div class="card um-detail" id="umDetail"></div></div></div>`;
  content.querySelectorAll("[data-f]").forEach((b) => (b.onclick = () => replace(`#/messages?f=${b.dataset.f}`)));
  let alive = true;

  const match = (x) => f === "all" || (f === "open" ? x.status !== "closed" : x.status === f);
  async function draw(d) {
    if (!d) { const r = await api("/api/messages"); if (!alive || !r.ok) return; d = r.data; }
    store.fleet && (store.fleet.usermsg_unread = d.unread);
    updateBadges();
    const list = d.messages.filter(match);
    FILTERS.forEach((s) => { const el = content.querySelector(`[data-n="${s}"]`); if (el) el.textContent = d.messages.filter((x) => s === "all" || (s === "open" ? x.status !== "closed" : x.status === s)).length; });
    document.getElementById("umCount").textContent = t("umUnread", { n: d.unread });
    document.getElementById("umRows").innerHTML = list.length ? list.map((x) => `<button class="um-row ${x.read ? "" : "unread"} ${x.id === open ? "on" : ""}" data-m="${x.id}">
        <span class="sw ${x.pc_state.state}"></span><b>${esc(x.pc)}</b><span class="mini">${esc(roomName(x.room))} · ${when(x.at)}</span>
        <span class="um-text">${esc(t("umT_" + x.template))}</span><span class="pillst ${x.status === "new" ? "warn" : x.status === "answered" || x.status === "coming" ? "ok" : "grey"}">${t("umS_" + x.status)}</span></button>`).join("")
      : `<p class="pad mini">${t("umEmpty")}</p>`;
    content.querySelectorAll("[data-m]").forEach((b) => (b.onclick = async () => {
      open = Number(b.dataset.m);
      replace(`#/messages?f=${f}&m=${open}`);
      const x = d.messages.find((y) => y.id === open);
      if (x && !x.read && !viewer) { const r = await api("/api/messages/act", { id: open, action: "read" }); if (r.ok) return draw(r.data); }
      draw(d);
    }));
    detail(d.messages.find((x) => x.id === open) || list[0], d);
  }

  function detail(x, d) {
    const el = document.getElementById("umDetail");
    if (!x) { el.innerHTML = `<p class="pad mini">${t("umPick")}</p>`; return; }
    const s = x.pc_state, iss = s.issues.length ? s.issues.map((c) => t("code_" + c)).join(", ") : t("umNoIssues");
    el.innerHTML = `<div class="card-h"><h2>${esc(x.pc)} · ${esc(roomName(x.room))}, ${t("seat")} ${x.seat}</h2><span class="sub">${when(x.at)} · ${t("umFrom_" + x.user)}</span></div>
      <div class="pad"><blockquote class="um-quote">${esc(t("umT_" + x.template))}</blockquote>
      <h3 class="um-h">${t("umState")}</h3>
      <div class="um-state"><span class="pillst ${s.state === "crit" ? "bad" : s.state === "warn" ? "warn" : s.state === "ok" ? "ok" : "grey"}">${t({ ok: "stOk", warn: "stWarn", crit: "stCrit", grey: "stGrey" }[s.state])}</span>
        <dl class="of-dl"><dt>CPU</dt><dd>${s.cpu}%</dd><dt>RAM</dt><dd>${s.ram}%</dd><dt>${t("umDisk")}</dt><dd>${s.disk}%</dd>
          <dt>${t("umTemp")}</dt><dd>${s.cpu_temp} °C <span class="mini">(${t("umNormal", { n: s.cpu_temp_normal })})</span></dd>
          <dt>${t("umUptime")}</dt><dd>${Math.round(s.uptime_h)} h</dd><dt>${t("umIssues")}</dt><dd>${esc(iss)}</dd></dl></div>
      <p class="mini">${t("umHint_" + x.template)}</p>
      <p><a class="btn sm" href="#/pc?name=${encodeURIComponent(x.pc)}">${t("fullView")} →</a> <a class="btn sm" href="#/rooms?room=${x.room}&pc=${encodeURIComponent(x.pc)}">${t("rooms")} →</a></p>
      ${x.coming_at && !x.reply ? `<div class="um-reply"><b>${t("umComingSent")}</b> <span class="mini">${when(x.coming_at)}</span><span class="mini">${t("umDelivered")}</span></div>` : ""}
      ${x.reply ? `<div class="um-reply"><b>${t("umYourReply")}</b> <span class="mini">${when(x.reply.at)}${x.reply.room_reply ? " · " + t("umRoomSent", { n: x.reply.room_reply }) : ""}</span><p>${esc(x.reply.text)}</p><span class="mini">${t("umDelivered")}</span></div>` : ""}
      ${viewer ? `<p class="mini">${t("vwReadOnly")}</p>` : `<form class="um-form" id="umForm"><label for="umReply">${t("umReplyL")}</label><textarea id="umReply" rows="3" maxlength="500" placeholder="${t("umReplyPh")}"></textarea>
        <div class="um-quick" role="group" aria-label="${t("umQuick")}"><span class="mini">${t("umQuick")}</span>${[...(d.quick?.[x.template] || []), ...(d.quick?.any || [])].map((q) =>
          `<button class="chip" type="button" data-q="${q}">${esc(t("umQ_" + q))}</button>`).join("")}</div>
        ${x.same_room ? `<label class="um-room"><input type="checkbox" id="umRoom" checked> ${t("umRoomAll", { n: x.same_room, room: esc(roomName(x.room)) })}</label>` : ""}
        <div class="um-acts"><button class="btn sm primary" type="submit">${t("umSend")}</button>
        ${x.status === "new" ? `<button class="btn sm" type="button" data-a="coming" title="${t("umComingTip")}">${t("umComing")}</button>` : ""}
        ${x.status === "closed" ? `<button class="btn sm" type="button" data-a="reopen">${t("umReopen")}</button>` : `<button class="btn sm" type="button" data-a="close">${t("umClose")}</button>`}
        <button class="btn sm ghost" type="button" data-a="unread">${t("umMarkUnread")}</button><span class="cf-err" id="umErr"></span></div></form>`}</div>`;
    const act = async (action, text) => {
      const r = await api("/api/messages/act", { id: x.id, action, text, room: action === "reply" && !!document.getElementById("umRoom")?.checked });
      if (r.ok) draw(r.data); else document.getElementById("umErr").textContent = t("umErr_" + r.data.error);
    };
    el.querySelector("#umForm")?.addEventListener("submit", (e) => { e.preventDefault(); act("reply", document.getElementById("umReply").value); });
    el.querySelectorAll("[data-a]").forEach((b) => (b.onclick = () => act(b.dataset.a)));
    el.querySelectorAll("[data-q]").forEach((b) => (b.onclick = () => { const ta = document.getElementById("umReply"); ta.value = t("umQ_" + b.dataset.q); ta.focus(); }));
  }

  draw();
  const unsub = onFleet(() => updateBadges());
  startPolling();
  const timer = setInterval(() => draw(), 10000);
  return () => { alive = false; clearInterval(timer); unsub(); };
}
