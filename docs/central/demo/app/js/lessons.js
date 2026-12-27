// "Ready for lessons": one sentence per room ("Sala 1: gotowe 23 z 24, PC-07: prawie pełny dysk · lekcja 3 do 10:35")
// and the lesson-times editor on the Rooms page. The server counts (lessons.py); this only words it.
import { esc } from "./shell.js";
import { lang, roomName, t } from "./i18n.js";

export const dayName = (i) => new Date(2024, 0, 1 + i).toLocaleDateString(lang(), { weekday: "short" });   // 1 Jan 2024 was a Monday

const dateText = (iso) => new Date(iso + "T12:00:00").toLocaleDateString(lang(), { day: "numeric", month: "short" });

export function lessonText(l) {
  if (!l || l.state === "none") return t("rdNone");
  if (l.state === "now") return t("rdNow", { n: l.n, end: l.end });
  if (l.state === "next") return t("rdNext", { start: l.start });
  if (l.state === "closed") return t("rdClosed", { label: esc(l.label), to: dateText(l.to) }) + (l.start ? " · " + t("rdBack", { day: dayName(l.day), start: l.start }) : "");
  return t(l.in_days === 1 ? "rdTomorrow" : "rdLater", { day: dayName(l.day), start: l.start });
}

function blockerText(b, link) {
  const pc = link ? `<a href="#/fleet?pc=${b.pc}&from=dash">${b.pc}</a>` : b.pc;
  if (b.why === "off") return t("rdOff", { pc });
  if (b.why === "unreach") return t("rdUnreach", { pc });
  return t("rdIssue", { pc, what: t("pn_" + b.code) });
}

// one room: "Sala 1: gotowe 23 z 24, PC-07: prawie pełny dysk · lekcja 3 do 10:35"
export function readySentence(r, { link = true, name = true, max = 2 } = {}) {
  const who = name ? (link ? `<a class="rd-room" href="#/rooms?room=${encodeURIComponent(r.room)}">${esc(roomName(r.room))}</a>` : esc(roomName(r.room))) + ": " : "";
  let s;
  if (!r.total) s = t("rdEmpty");
  else if (r.ready === r.total) s = t("rdAll", { total: r.total });
  else {
    s = t("rdCount", { ready: r.ready, total: r.total }) + ", " + r.blockers.slice(0, max).map((b) => blockerText(b, link)).join(", ");
    if (r.blockers.length > max) s += " " + t("rdMore", { n: r.blockers.length - max });
  }
  return `<span class="rd ${!r.total ? "" : r.ready === r.total ? "ok" : r.blockers.some((b) => b.rank === 0) ? "crit" : "warn"}">${who}${s}</span>` +
    `<span class="rd-l">${r.maint ? t("rdMaint") + " · " : ""}${lessonText(r.lesson)}</span>`;
}

export function readyLine(rows) {
  if (!rows?.length) return "";
  return `<b class="rd-t">${t("rdTitle")}</b>` + rows.map((r) => `<span class="rd-one">${readySentence(r)}</span>`).join("");
}

// the lesson-times editor: school days and lessons, checked again by the server
export function planEditor(el, room, plan, onSave, onReset) {
  let days = [...plan.days], lessons = plan.lessons.map((x) => [...x]);
  const draw = () => {
    el.innerHTML = `<div class="lp-days" role="group" aria-label="${t("lpDays")}"><span class="mini">${t("lpDays")}</span>${[0, 1, 2, 3, 4, 5, 6].map((d) =>
      `<button class="chip ${days.includes(d) ? "on" : ""}" data-d="${d}" aria-pressed="${days.includes(d)}">${dayName(d)}</button>`).join("")}</div>
      <ol class="lp-list">${lessons.map(([a, z], i) => `<li><span class="mini">${i + 1}.</span>
        <input type="time" value="${a}" data-i="${i}" data-k="0" aria-label="${t("lpStart", { n: i + 1 })}"> <span aria-hidden="true">-</span>
        <input type="time" value="${z}" data-i="${i}" data-k="1" aria-label="${t("lpEnd", { n: i + 1 })}">
        <button class="btn ghost sm" data-del="${i}" aria-label="${t("lpDel", { n: i + 1 })}">✕</button></li>`).join("") || `<li class="mini">${t("lpNoLessons")}</li>`}</ol>
      <div class="lp-acts"><button class="btn sm" id="lpAdd" ${lessons.length >= 12 ? "disabled" : ""}>+ ${t("lpAdd")}</button>
        <button class="btn sm primary" id="lpSave">${t("lpSave")}</button>
        ${plan.custom ? `<button class="btn sm ghost" id="lpReset">${t("lpReset")}</button>` : `<span class="mini">${t("lpSchool")}</span>`}</div>
      <p class="mini lp-msg" id="lpMsg" role="status"></p>`;
    el.querySelectorAll("[data-d]").forEach((b) => (b.onclick = () => { const d = +b.dataset.d; days = days.includes(d) ? days.filter((x) => x !== d) : [...days, d]; draw(); }));
    el.querySelectorAll("input[type=time]").forEach((i) => (i.onchange = () => { lessons[+i.dataset.i][+i.dataset.k] = i.value; }));
    el.querySelectorAll("[data-del]").forEach((b) => (b.onclick = () => { lessons.splice(+b.dataset.del, 1); draw(); }));
    el.querySelector("#lpAdd").onclick = () => {
      const last = lessons[lessons.length - 1];
      const plus = (s, m) => { const [h, mm] = s.split(":").map(Number); const v = Math.min(h * 60 + mm + m, 23 * 60 + 59); return `${String(Math.floor(v / 60)).padStart(2, "0")}:${String(v % 60).padStart(2, "0")}`; };
      lessons.push(last ? [plus(last[1], 10), plus(last[1], 55)] : ["08:00", "08:45"]);
      draw();
    };
    el.querySelector("#lpSave").onclick = async () => {
      const err = await onSave({ days: days.sort(), lessons });
      el.querySelector("#lpMsg").textContent = err ? t("lpErr_" + err) : t("lpSaved");
    };
    const rs = el.querySelector("#lpReset");
    if (rs) rs.onclick = onReset;
  };
  draw();
}

// the school calendar: days off for the whole school or this room, kept on the server (lessons.py)
export function closuresEditor(el, room, rows, canEdit, act) {
  if (!el) return;
  const today = new Date().toISOString().slice(0, 10);
  el.innerHTML = `<p class="mini">${t("coSub")}</p>
    <ul class="co-list">${rows.length ? rows.map((c) => `<li><span class="co-d">${dateText(c.from)}${c.to !== c.from ? " - " + dateText(c.to) : ""}</span>
      <b>${esc(c.label)}</b><span class="mini">${c.room ? t("coRoomOnly") : t("coSchool")}</span>
      ${canEdit ? `<button class="btn ghost sm" data-co="${c.i}" aria-label="${t("coDel", { label: esc(c.label) })}">✕</button>` : ""}</li>`).join("") : `<li class="mini">${t("coNone")}</li>`}</ul>
    ${canEdit ? `<form class="co-add" id="coForm"><label>${t("coFrom")}<input type="date" id="coFrom" value="${today}" required></label>
      <label>${t("coTo")}<input type="date" id="coTo" value="${today}"></label>
      <label class="co-lbl">${t("coLabel")}<input type="text" id="coLabel" maxlength="40" placeholder="${t("coLabelPh")}" required></label>
      <label>${t("coScope")}<select id="coScope"><option value="">${t("coSchool")}</option><option value="${esc(room)}">${t("coThisRoom", { room: esc(roomName(room)) })}</option></select></label>
      <button class="btn sm primary" type="submit">${t("coAdd")}</button></form><p class="mini lp-msg" id="coMsg" role="status"></p>` : ""}`;
  el.querySelectorAll("[data-co]").forEach((b) => (b.onclick = async () => { await act("closure_del", { i: +b.dataset.co }); }));
  const form = el.querySelector("#coForm");
  if (form) form.onsubmit = async (e) => {
    e.preventDefault();
    const err = await act("closure_add", { from: el.querySelector("#coFrom").value, to: el.querySelector("#coTo").value, label: el.querySelector("#coLabel").value, room: el.querySelector("#coScope").value });
    const msg = el.querySelector("#coMsg");
    if (err && msg) msg.textContent = t("coErr_" + err);
  };
}
