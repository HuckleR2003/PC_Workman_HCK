// Rooms and seats: each room as it stands, PCs in their real places, maintenance windows.
import { drawThresholdCard } from "../thcard.js";
import { help } from "../help.js";
import { roomName, shortText, stateLabel, t } from "../i18n.js";
import { api, onFleet, startPolling, store } from "../store.js";
import { esc, shell, updateBadges } from "../shell.js";
import { replace } from "../nav.js";
import { contextMenu } from "../ctxmenu.js";
import { tipHtml } from "./dashboard.js";
import { fromLocalInput, presets, toLocalInput, when } from "../when.js";
import { closuresEditor, planEditor, readySentence } from "../lessons.js";

const WRENCH = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M14.5 6.5a4 4 0 005 5L13 18a2.1 2.1 0 01-3-3z"/><path d="M14.5 6.5L17 4l3 3-2.5 2.5"/></svg>';

// map layers: the room plan coloured by a reading instead of the state (one hue, darker = more)
const LAYERS = ["state", "temp", "load", "age"];
const RAMP = ["rgba(167,139,250,.10)", "rgba(167,139,250,.22)", "rgba(167,139,250,.34)", "rgba(167,139,250,.48)", "rgba(167,139,250,.64)"];
function layerValue(layer, m) {
  if (layer === "age") return m.year ? new Date().getFullYear() - m.year : null;
  if (!m.paired || !m.online || m.outside_plan || m.unreachable) return null;
  if (layer === "temp") return m.cpu_temp && m.cpu_temp_normal ? m.cpu_temp - m.cpu_temp_normal : null;
  if (layer === "load") return m.cpu;
  return null;
}
function layerText(layer, v, m) {
  if (layer === "temp") return m ? t("lyTempV", { d: (v > 0 ? "+" : "") + v, n: m.cpu_temp }) : `${v > 0 ? "+" : ""}${v} °C`;
  if (layer === "load") return `CPU ${v}%`;
  if (layer === "age") return t("lyAgeV", { n: v });
  return "";
}

// Seat faults the agent cannot see (a broken mouse, a dead monitor): reported by the person at the seat.
const SEATICON = { mouse: "🖱", keyboard: "⌨", monitor: "▭", headset: "🎧" };

export function roomsView(params) {
  const content = shell("rooms", t("rooms"), t("rmTitle"));
  const want = params.get("pc") || "";
  let roomId = params.get("room") || "";
  let layer = LAYERS.includes(params.get("layer")) ? params.get("layer") : "state";
  let rooms = null, edit = false, pos = null, grabbed = "";

  content.innerHTML = `
  <div class="rm">
    <div id="shelf"></div>
    <div class="filters" id="roomTabs"></div>
    <div class="rm-grid">
      <div class="card rm-card">
        <div class="card-h"><h2 id="rmName"></h2><span class="sub" id="rmSub"></span><div class="right" id="mapBtns"></div></div>
        <div id="maintBanner"></div>
        <div class="rm-layers" id="rmLayers" role="group" aria-label="${t("lyShow")}"><span class="mini">${t("lyShow")}</span>${LAYERS.map((k) =>
          `<button class="chip ${k === layer ? "on" : ""}" data-layer="${k}" aria-pressed="${k === layer}">${t("ly_" + k)}</button>`).join("")}<span class="ly-legend" id="lyLegend"></span></div>
        <div class="rm-front">${t("rmFront")}</div>
        <div class="rm-map" id="map" role="grid" aria-label="${t("rmMapLabel")}"></div>
        <div class="honey-foot rm-foot"><div class="legend"><span><span class="sw ok"></span>${t("stOk")}</span><span><span class="sw warn"></span>${t("stWarn")}</span><span><span class="sw crit"></span>${t("stCrit")}</span><span><span class="sw grey"></span>${t("stGrey")}</span><span class="lg-m">${WRENCH} ${t("rmMaint")}</span></div>
          <span class="mini" id="rmHint">${t("rmHint")}</span></div>
        <div class="tip rm-tip" id="rmTip" style="display:none"></div>
      </div>
      <div class="side-col">
        <div class="card rd-card"><div class="card-h"><h2>${t("rdTitle")}</h2><span class="sub" id="rdSub"></span></div>
          <div class="pad"><p class="rd-big" id="rdLine"></p><details class="lp" id="lpBox"><summary>${t("lpTitle")}</summary><div id="lpEd"></div></details>
            <details class="lp" id="coBox"><summary>${t("coTitle")} <span class="mini" id="coN"></span></summary><div id="coEd"></div></details></div></div>
        <div class="card"><div class="card-h"><h2>${t("rmNow")}</h2></div><div class="rm-sum" id="sum"></div></div>
        <div class="card" id="maintCard"></div>
        <div class="card rm-off"><div class="card-h"><h2>${t("rmOffT")} ${help("shelf")}</h2></div><div class="pad" id="rmOff"></div></div>
      </div>
    </div>
    <div class="card rm-th"><div class="card-h"><h2 id="rmThT"></h2> ${help("inherit")}<span class="sub">${t("thRoomSub")}</span></div><div id="rmTh" class="th-box"></div>
    </div>
  </div>`;

  async function loadRooms() {
    const r = await api("/api/rooms");
    if (!r.ok) return;
    rooms = r.data;
    drawShelf();
    const m = want && store.fleet?.byName[want];
    if (!roomId) roomId = m ? m.room : rooms.rooms[0].id;
    if (!rooms.rooms.some((x) => x.id === roomId)) roomId = rooms.rooms[0].id;
    build();
  }
  const room = () => rooms.rooms.find((x) => x.id === roomId);

  // New PCs let in from the pairing queue wait here until someone confirms where they stand.
  function drawShelf() {
    const el = document.getElementById("shelf"), list = rooms.unplaced || [];
    if (!list.length) { el.innerHTML = ""; return; }
    const free = (rid) => {
      const r = rooms.rooms.find((x) => x.id === rid);
      if (!r) return [];
      const used = new Set(Object.values(r.positions).map((p) => p.join(",")));
      const out = [];
      for (let y = 0; y < r.rows; y++) for (let x = 0; x < r.cols; x++) if (!used.has(x + "," + y)) out.push([x, y]);
      return out;
    };
    el.innerHTML = `<div class="card shelf"><div class="card-h"><h2>${t("shUnassigned", { n: list.length })} ${help("shelf")}</h2><span class="sub">${t("shSub2")}</span></div>
      <div class="shelf-list">${list.map((u) => `<div class="shelf-it" data-pc="${u.pc}"><div><b>${u.pc}</b><span class="mini">${esc(u.model)}${u.why === "taken_off" ? " · " + t("shTakenOff", { when: when(u.taken_off_at) }) : u.joined_at ? " · " + t("shJoined", { when: when(u.joined_at) }) : ""}</span>
          <span class="mini">${t("shFrom", { room: esc(roomName(u.room)), seat: u.seat })}</span></div>
        <div class="shelf-act"><button class="btn sm primary" data-place="${u.pc}">${t("shPlaceSeat", { seat: u.seat })}</button>
          <select data-cell="${u.pc}" aria-label="${t("shPick")}"><option value="">${t("shPick")}</option>${free(u.room).map(([x, y]) => `<option value="${x},${y}">${t("shCell", { row: y + 1, col: x + 1 })}</option>`).join("")}</select>
          <a class="btn sm" href="#/fleet?pc=${u.pc}&from=rooms">${t("shOpen")}</a></div></div>`).join("")}</div>
      <p class="mini pad">${t("shWhy")}</p></div>`;
    const place = async (pc, cell) => {
      const u = list.find((x) => x.pc === pc);
      const r = await api("/api/rooms/place", { pc, room: u.room, cell });
      if (r.ok) { rooms = r.data; roomId = u.room; drawShelf(); build(); replace(`#/rooms?room=${u.room}&pc=${pc}`); }
      else document.querySelector(`.shelf-it[data-pc="${pc}"] .mini:last-child`).textContent = t("sh_" + r.data.error);
    };
    el.querySelectorAll("[data-place]").forEach((b) => (b.onclick = () => place(b.dataset.place, null)));
    el.querySelectorAll("[data-cell]").forEach((sel) => (sel.onchange = () => { if (sel.value) place(sel.dataset.cell, sel.value.split(",").map(Number)); }));
  }

  let thRoom = null;
  // "Ready for lessons" for this room and its lesson times (the admin edits them; a teacher only reads them)
  let lesData = null, lpRoom = "";
  async function loadLessons() {
    const x = await api("/api/lessons");
    if (x.ok) { lesData = x.data; drawLessons(); }
  }
  function drawLessons(force) {
    const r = room(), row = r && lesData?.rooms.find((x) => x.room === r.id);
    const line = document.getElementById("rdLine");
    if (!line) return;
    if (!row) { line.innerHTML = ""; return; }
    line.innerHTML = readySentence(row, { name: false, max: 4 });
    document.getElementById("rdSub").textContent = row.total ? `${row.ready} / ${row.total}` + (row.not_counted ? " · " + t("rdNotCounted", { n: row.not_counted }) : "") : "";
    const mine = lesData.closures.filter((c) => !c.room || c.room === r.id);
    document.getElementById("coN").textContent = mine.length ? `· ${mine.length}` : "";
    closuresEditor(document.getElementById("coEd"), r.id, mine, !store.status?.acting, async (action, body) => {
      const x = await api("/api/rooms/" + action, body);
      if (!x.ok) return x.data?.error || "x";
      lesData = x.data; drawLessons(true);
      return null;
    });
    if (!force && lpRoom === r.id) return;
    lpRoom = r.id;
    const ed = document.getElementById("lpEd");
    if (store.status?.acting) {                   // a teacher sees the times, cannot change them
      ed.innerHTML = `<p class="mini">${row.plan.lessons.length ? row.plan.lessons.map(([a, z], i) => `${i + 1}. ${a}-${z}`).join(" · ") : t("lpNoLessons")}</p>`;
      return;
    }
    planEditor(ed, r.id, row.plan, async (plan) => {
      const x = await api("/api/rooms/lessons_save", { room: r.id, plan });
      if (!x.ok) return x.data?.error || "x";
      lesData = x.data; drawLessons(true);
      return null;
    }, async () => {
      const x = await api("/api/rooms/lessons_reset", { room: r.id });
      if (x.ok) { lesData = x.data; drawLessons(true); }
    });
  }

  function build() {
    const r = room(), f = store.fleet;
    if (!r || !f) return;
    if (lpRoom !== r.id) { if (lesData) drawLessons(); else loadLessons(); }
    if (thRoom !== r.id) {                 // this room's thresholds: drawn when the room changes, not on every refresh
      thRoom = r.id;
      document.getElementById("rmThT").textContent = t("thRoomT", { room: roomName(r.id) });
      drawThresholdCard(document.getElementById("rmTh"), "rooms", r.id);
      const off = document.getElementById("rmOff");
      off.innerHTML = `<p class="mini">${t("rmOffSub")}</p><div class="pr-row"><select id="rmOffPc" aria-label="${t("rmOffPick")}">${r.pcs.map((n) => `<option>${esc(n)}</option>`).join("")}</select>
        <button class="btn sm" id="rmOffGo">${t("rmOffGo")}</button></div><p class="mini" id="rmOffMsg"></p>`;
      document.getElementById("rmOffGo").onclick = async () => {
        const pc = document.getElementById("rmOffPc").value;
        const res = await api("/api/rooms/take_off", { pc, room: r.id });
        if (!res.ok) { document.getElementById("rmOffMsg").textContent = t("sh_" + res.data.error); return; }
        rooms = res.data; thRoom = null; drawShelf(); build();
        document.getElementById("shelf").scrollIntoView({ behavior: "smooth", block: "start" });
      };
    }
    if (!edit) pos = JSON.parse(JSON.stringify(r.positions));
    document.getElementById("roomTabs").innerHTML = rooms.rooms.map((x) => {
      const ms = x.pcs.map((n) => f.byName[n]).filter(Boolean);
      const c = { crit: 0, warn: 0, ok: 0, grey: 0 }; ms.forEach((m) => c[m.state]++);
      return `<button class="chip rm-tab ${x.id === roomId ? "on" : ""}" data-room="${x.id}">${roomName(x.id)} · ${ms.length}
        <span class="mbar">${["crit", "warn", "ok", "grey"].map((s) => (c[s] ? `<i style="flex:${c[s]};background:var(--${s})"></i>` : "")).join("")}</span>${x.maint ? WRENCH : ""}</button>`;
    }).join("");
    document.querySelectorAll("[data-room]").forEach((b) => (b.onclick = () => { if (edit) return; roomId = b.dataset.room; replace(`#/rooms?room=${roomId}`); }));
    document.getElementById("rmName").textContent = roomName(r.id);
    document.getElementById("rmSub").textContent = `${r.pcs.length} ${t("pcs")}` + (r.custom ? " · " + t("rmCustom") : "");
    document.getElementById("mapBtns").innerHTML = edit
      ? `<button class="btn" id="eReset">${t("rmReset")}</button><button class="btn" id="eCancel">${t("rmCancel")}</button><button class="btn primary" id="eSave">${t("rmSave")}</button>`
      : `<a class="chip" href="#/problems?room=${r.id}">${t("problems")} →</a><button class="chip" id="eStart">${t("rmEdit")}</button>`;
    if (edit) {
      document.getElementById("eCancel").onclick = () => { edit = false; build(); };
      document.getElementById("eReset").onclick = async () => { const x = await api("/api/rooms/reset", { room: r.id }); if (x.ok) { rooms = x.data; edit = false; build(); } };
      document.getElementById("eSave").onclick = async () => {
        const x = await api("/api/rooms/layout", { room: r.id, positions: pos });
        if (x.ok) { rooms = x.data; edit = false; build(); } else document.getElementById("rmHint").textContent = t("rmErr");
      };
    } else document.getElementById("eStart").onclick = () => { edit = true; build(); document.querySelector(".seat")?.focus(); };
    document.getElementById("rmHint").textContent = t(edit ? "rmEditHint" : "rmHint");

    const map = document.getElementById("map");
    map.classList.toggle("editing", edit);
    map.style.gridTemplateColumns = `repeat(${r.cols}, minmax(0, 1fr))`;
    map.style.setProperty("--cols", r.cols);           // phones: the same plan, seats at a readable width, scrolled sideways
    map.style.gridTemplateRows = `repeat(${r.rows}, auto)`;
    const taken = new Set(Object.values(pos).map((p) => p.join(",")));
    let html = "";
    for (const pc of r.pcs) {
      const [c, y] = pos[pc];
      html += `<div class="seat" data-pc="${pc}" role="button" tabindex="0" draggable="${edit}" style="grid-column:${c + 1};grid-row:${y + 1}"></div>`;
    }
    if (edit) for (let y = 0; y < r.rows; y++) for (let c = 0; c < r.cols; c++) if (!taken.has(c + "," + y)) html += `<div class="cell" data-cell="${c},${y}" style="grid-column:${c + 1};grid-row:${y + 1}"></div>`;
    map.innerHTML = html;
    wire(map);
    paint();
    maintCard();
    if (want && !edit) {
      const el = map.querySelector(`[data-pc="${CSS.escape(want)}"]`);
      if (el) { el.classList.add("hl"); el.scrollIntoView({ block: "nearest" }); }
    }
  }

  function moveTo(pc, cell) {
    const other = Object.keys(pos).find((k) => pos[k].join(",") === cell.join(","));
    if (other) pos[other] = pos[pc];
    pos[pc] = cell;
    build();
    document.querySelector(`.seat[data-pc="${CSS.escape(pc)}"]`)?.focus();
  }

  function wire(map) {
    const tip = document.getElementById("rmTip");
    map.querySelectorAll(".seat").forEach((el) => {
      const pc = el.dataset.pc;
      el.onclick = () => { if (!edit) location.hash = `#/fleet?pc=${pc}&from=rooms`; };
      el.onkeydown = (e) => {
        if (!edit) { if (e.key === "Enter") el.click(); return; }
        const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
        if (!d) return;
        e.preventDefault();
        const r = room(), [c, y] = pos[pc], nc = c + d[0], ny = y + d[1];
        if (nc >= 0 && ny >= 0 && nc < r.cols && ny < r.rows) moveTo(pc, [nc, ny]);
      };
      el.onmouseenter = (e) => { if (edit) return; const m = store.fleet.byName[pc]; tip.innerHTML = tipHtml({ st: m.state, m }); tip.style.display = "block"; place(e); };
      el.onmousemove = (e) => place(e);
      el.onmouseleave = () => (tip.style.display = "none");
      el.oncontextmenu = (e) => {
        if (edit) return;
        e.preventDefault();
        contextMenu(e.clientX, e.clientY, [
          { label: t("openInFleet"), run: () => (location.hash = `#/fleet?pc=${pc}&from=rooms`) },
          { label: t("rmProblemsOf", { pc }), run: () => (location.hash = `#/problems?status=all&pc=${pc}`) },
          "-",
          { label: t("rmEdit"), run: () => { edit = true; build(); } },
        ]);
      };
      el.ondragstart = (e) => { grabbed = pc; e.dataTransfer.effectAllowed = "move"; el.classList.add("drag"); };
      el.ondragend = () => el.classList.remove("drag");
    });
    const target = (el) => (el.dataset.cell ? el.dataset.cell.split(",").map(Number) : pos[el.dataset.pc]);
    map.querySelectorAll(".seat, .cell").forEach((el) => {
      el.ondragover = (e) => { if (edit && grabbed) { e.preventDefault(); el.classList.add("over"); } };
      el.ondragleave = () => el.classList.remove("over");
      el.ondrop = (e) => { e.preventDefault(); el.classList.remove("over"); if (grabbed && el.dataset.pc !== grabbed) moveTo(grabbed, target(el)); grabbed = ""; };
    });
    function place(e) {
      const box = document.querySelector(".rm-card").getBoundingClientRect();
      let x = e.clientX - box.left + 16, y = e.clientY - box.top + 12;
      if (x + 300 > box.width) x = e.clientX - box.left - 316;
      tip.style.left = x + "px"; tip.style.top = Math.min(y, box.height - 240) + "px";
    }
  }

  content.querySelectorAll("[data-layer]").forEach((b) => (b.onclick = () => {
    layer = b.dataset.layer;
    content.querySelectorAll("[data-layer]").forEach((x) => { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", x === b); });
    replace(`#/rooms?room=${roomId}${layer === "state" ? "" : "&layer=" + layer}`);
    paint();
  }));

  // live colours and labels, without rebuilding the map (keeps focus and drag)
  function paint() {
    const f = store.fleet, r = room();
    if (!f || !r) return;
    const lv = (m) => layerValue(layer, m);
    const vals = r.pcs.map((n) => f.byName[n]).filter(Boolean).map(lv).filter((v) => v != null);
    const lo = vals.length ? Math.min(...vals) : 0, hi = vals.length ? Math.max(...vals) : 0;
    const leg = document.getElementById("lyLegend");
    if (leg) leg.innerHTML = layer === "state" ? "" : vals.length ? `<span class="mini">${layerText(layer, lo)}</span>${RAMP.map((c) => `<i style="background:${c}"></i>`).join("")}<span class="mini">${layerText(layer, hi)}</span>`
      : `<span class="mini">${t("lyNoData")}</span>`;
    const label = (m) => {
      if (!m.paired) return t(m.pairing === "rejected" ? "rmRejected" : "waiting");
      if (m.outside_plan) return t("stOutPlan");
      if (m.unreachable) return t("unreachShort", { dev: m.unreachable });
      if (!m.online) return t("offSinceShort", { at: when(Date.now() / 1000 - m.last_seen_s) });
      if (m.maint) return t("rmMaint");
      if (m.issues.length) return shortText(m.issues[0], m);
      if (m.learning_day) return t("learnShort", { d: m.learning_day });
      if (m.agent === "stale") return t("agent_stale");
      return t("stOk");
    };
    for (const pc of r.pcs) {
      const el = document.querySelector(`.seat[data-pc="${CSS.escape(pc)}"]`), m = f.byName[pc];
      if (!el || !m) continue;
      const st = m.problem_status || [];
      el.className = `seat st-${m.state}${m.maint ? " maint" : ""}${el.classList.contains("hl") ? " hl" : ""}`;
      el.setAttribute("aria-label", `${pc}, ${t("seat")} ${m.seat}, ${stateLabel(m.state, m)}: ${label(m)}`);
      const v = layer === "state" ? null : lv(m);
      el.style.background = layer === "state" || v == null ? "" : RAMP[hi > lo ? Math.min(RAMP.length - 1, Math.floor(((v - lo) / (hi - lo)) * RAMP.length)) : 0];
      el.classList.toggle("ly-on", layer !== "state");
      el.innerHTML = `<div class="s1"><b>${pc}</b></div>
        <div class="s2">${esc(layer === "state" ? label(m) : v == null ? t("lyNone") : layerText(layer, v, m))}</div>
        <div class="s3"><span>${m.tags.includes("teacher-desk") ? `<span class="tdesk" title="${t("rmTeacher")}">${t("rmTeacher")}</span>` : `${t("seatShort")} ${m.seat}`}</span><span class="ic">${m.maint ? `<span title="${esc(m.maint_name)}">${WRENCH}</span>` : ""}${st.includes("taken") ? `<i title="${t("prTab_taken")}">✓</i>` : ""}${st.includes("snoozed") ? `<i title="${t("prTab_snoozed")}">z</i>` : ""}${m.learning_day ? `<i title="${t("learnShort", { d: m.learning_day })}">L</i>` : ""}${(rooms.seat_faults?.[pc] || []).map((x) => `<a class="seat-fault" href="#/messages?f=open&m=${x.id}" title="${esc(t("umT_" + x.template))}" aria-label="${esc(t("umT_" + x.template))}" onclick="event.stopPropagation()">${SEATICON[x.template] || "!"}</a>`).join("")}</span></div>`;
    }
    const ms = r.pcs.map((n) => f.byName[n]).filter(Boolean);
    const n = (fn) => ms.filter(fn).length;
    const line = (cls, label, v, href) => `<a class="srow" href="${href}"><span class="sw ${cls}"></span><span>${label}</span><span></span><b class="num">${v}</b></a>`;
    document.getElementById("sum").innerHTML =
      line("crit", t("stCrit"), n((m) => m.state === "crit"), `#/fleet?state=crit&from=rooms`) +
      line("warn", t("stWarn"), n((m) => m.state === "warn"), `#/fleet?state=warn&from=rooms`) +
      line("ok", t("stOk"), n((m) => m.state === "ok"), `#/fleet?state=ok&from=rooms`) +
      line("grey", t("stOff"), n((m) => m.paired && !m.online && !m.unreachable), `#/fleet?state=grey&from=rooms`) +
      (n((m) => m.outside_plan) ? line("grey", t("stOutPlan"), n((m) => m.outside_plan), `#/account`) : "") +
      (n((m) => m.unreachable) ? line("grey", t("stNoData"), n((m) => m.unreachable), `#/problems?room=${r.id}`) : "") +
      line("grey", t("stUnpaired"), n((m) => !m.paired), `#/tests`) +
      `<p class="mini rm-sum-note">${t("rmSumNote", { n: n((m) => m.learning_day) })}</p>`;
  }

  // maintenance windows that touch this room (its own, a tag such as "exams", the whole fleet)
  function winText(w) {
    const D = t("weekdaysShort").split(",");
    if (w.kind === "once") return t("wOnce", { a: when(w.start), z: when(w.end) });
    if (w.kind === "range") return t("wRange", { a: w.from_date, z: w.to_date });
    return t("wWeekly", { days: w.days.map((d) => D[d]).join(", "), a: w.from_time, z: w.to_time }) + (w.until_date ? " " + t("wUntilDate", { d: w.until_date }) : "");
  }
  function scopeText(w) {
    if (w.scope.kind === "all") return t("wScopeAll");
    if (w.scope.kind === "tag") return t("wScopeTag", { tag: t("tag_" + w.scope.value) });
    return t("wScopeRoom", { room: roomName(w.scope.value) });
  }

  function maintCard() {
    const r = room(), el = document.getElementById("maintCard"), banner = document.getElementById("maintBanner");
    const down = rooms.outages?.[r.id];
    banner.innerHTML = (down ? `<div class="rm-banner down"><span class="sw crit"></span><span>${t("rmDown", { dev: "SW-" + r.id.toUpperCase(), at: when(down.start), n: r.pcs.filter((n) => store.fleet.byName[n]?.unreachable).length })}</span><a class="chip" href="#/problems?room=${r.id}">${t("problems")} →</a></div>` : "") +
      (r.maint ? `<div class="rm-banner">${WRENCH}<span>${t("rmMaintOn", { at: when(r.maint.until) })}: <b>${esc(r.maint.comment)}</b></span></div>` : "");
    const full = (id) => rooms.windows.find((w) => w.id === id) || {};
    const wins = (r.windows || []).map((w) => ({ ...full(w.id), ...w })).sort((a, b) => (b.active - a.active) || ((a.next || a.ends || 0) - (b.next || b.ends || 0)));
    const list = wins.length ? `<ul class="wins">${wins.map((w) => `<li class="${w.active ? "on" : ""}">
        <div class="w1"><b>${esc(w.name)}</b>${w.active ? `<span class="pillst warn">${t("rmActive")}</span>` : ""}</div>
        <div class="mini">${scopeText(w)}${w.scope.kind !== "room" ? " · " + t("wPcsHere", { n: w.pcs }) : ""} · ${winText(w)}</div>
        <div class="mini">${w.active ? t("wEnds", { at: when(w.ends) }) : w.next ? t("wNext", { at: when(w.next) }) : ""}</div>
        <div class="w2">${w.active && w.kind === "once" ? `<button class="btn sm" data-wend="${w.id}">${t("rmEnd")}</button>` : ""}<button class="btn sm" data-wdel="${w.id}">${t("wDelete")}</button></div></li>`).join("")}</ul>`
      : `<p class="mini">${t("wNone")}</p>`;
    const ps = presets().slice(1);
    el.innerHTML = `<div class="card-h"><h2>${t("rmMaintTitle")} ${help("maint")}</h2>${r.maint ? `<span class="pillst warn">${t("rmActive")}</span>` : ""}</div>
      <div class="det"><p class="mini">${t("rmMaintWhat")}</p>${list}
        ${r.maint && r.maint.kind === "once" && r.maint.scope?.kind === "room" ? `<button class="btn" id="mEnd">${t("rmEnd")}</button>` : `
        <div class="hist-h"><span>${t("wQuick")}</span></div>
        <div class="field"><label for="mUntil">${t("rmUntil")}</label>
          <div class="opts">${ps.map((x, i) => `<button class="opt ${i === 2 ? "on" : ""}" data-at="${x.at}">${x.label}</button>`).join("")}</div>
          <input type="datetime-local" id="mUntil" value="${toLocalInput(ps[2].at)}"></div>
        <div class="field"><label for="mWhy">${t("rmWhy")}<span>${t("required")}</span></label><input id="mWhy" maxlength="300" placeholder="${t("rmWhyPh")}"></div>
        <button class="btn primary" id="mGo">${t("rmStart", { room: roomName(r.id) })}</button>`}
        <div class="err" id="mErr" role="alert"></div>
        <button class="btn wide" id="wPlan" aria-expanded="false">${t("wPlan")}</button>
        <div id="wForm" hidden></div></div>`;
    const err = (x) => (document.getElementById("mErr").textContent = t("rmErr_" + (x.data.error || "net")));
    const after = (x) => { if (x.ok) { rooms = x.data; build(); store.fleet && updateBadges(); } else err(x); };
    el.querySelectorAll("[data-wend]").forEach((b) => (b.onclick = async () => after(await api("/api/rooms/window_end", { id: b.dataset.wend }))));
    el.querySelectorAll("[data-wdel]").forEach((b) => (b.onclick = async () => after(await api("/api/rooms/window_delete", { id: b.dataset.wdel }))));
    const end = document.getElementById("mEnd");
    if (end) end.onclick = async () => after(await api("/api/rooms/maint_end", { room: r.id }));
    el.querySelectorAll("[data-at]").forEach((b) => (b.onclick = () => {
      el.querySelectorAll("[data-at]").forEach((x) => x.classList.toggle("on", x === b));
      document.getElementById("mUntil").value = toLocalInput(Number(b.dataset.at));
    }));
    const go = document.getElementById("mGo");
    if (go) go.onclick = async () => after(await api("/api/rooms/maint", { room: r.id, until: fromLocalInput(document.getElementById("mUntil").value), comment: document.getElementById("mWhy").value }));
    document.getElementById("wPlan").onclick = (e) => {
      const f = document.getElementById("wForm"); f.hidden = !f.hidden; e.currentTarget.setAttribute("aria-expanded", String(!f.hidden));
      if (!f.hidden) planner(f, r);
    };
  }

  // the full form: a name, where it applies, and when (once, a run of days, every week), with three ready templates
  function planner(f, r) {
    const today = new Date(), iso = (d) => d.toISOString().slice(0, 10);
    const plus = (n) => { const d = new Date(today); d.setDate(d.getDate() + n); return d; };
    const D = t("weekdaysShort").split(",");
    const TPL = {
      winter: { name: t("wTplWinterName"), scope_kind: "all", kind: "range", from_date: iso(plus(1)), to_date: iso(plus(14)) },
      reno: { name: t("wTplRenoName"), scope_kind: "room", scope_value: r.id, kind: "once", start: Date.now() / 1000, end: Date.now() / 1000 + 14 * 86400 },
      exam: { name: t("wTplExamName"), scope_kind: "tag", scope_value: "exams", kind: "weekly", days: [1], from_time: "08:00", to_time: "12:00" },
    };
    f.innerHTML = `<div class="wf">
      <div class="opts">${Object.keys(TPL).map((k) => `<button class="opt" data-tpl="${k}">${t("wTpl_" + k)}</button>`).join("")}</div>
      <div class="field"><label for="wName">${t("wName")}<span>${t("required")}</span></label><input id="wName" maxlength="80"></div>
      <div class="field"><label for="wScope">${t("wScope")}</label><select id="wScope">
        <option value="room:${r.id}">${t("wScopeRoom", { room: roomName(r.id) })}</option>
        ${rooms.tags.map((g) => `<option value="tag:${g}">${t("wScopeTag", { tag: t("tag_" + g) })}</option>`).join("")}
        <option value="all:">${t("wScopeAll")}</option></select></div>
      <div class="field"><span class="lbl">${t("wKind")}</span><div class="opts" role="radiogroup">${["once", "range", "weekly"].map((k, i) => `<label class="opt"><input type="radio" name="wKind" value="${k}" ${i === 0 ? "checked" : ""}> ${t("wKind_" + k)}</label>`).join("")}</div></div>
      <div class="wk wk-once"><div class="field"><label for="wA">${t("wFrom")}</label><input type="datetime-local" id="wA"></div><div class="field"><label for="wZ">${t("wTo")}</label><input type="datetime-local" id="wZ"></div></div>
      <div class="wk wk-range" hidden><div class="field"><label for="wDa">${t("wFromDay")}</label><input type="date" id="wDa"></div><div class="field"><label for="wDz">${t("wToDay")}</label><input type="date" id="wDz"></div></div>
      <div class="wk wk-weekly" hidden><div class="field"><span class="lbl">${t("wDays")}</span><div class="opts">${D.map((d, i) => `<label class="opt"><input type="checkbox" name="wDay" value="${i}"> ${d}</label>`).join("")}</div></div>
        <div class="field"><label for="wFt">${t("wHours")}</label><span class="wh"><input type="time" id="wFt" value="08:00"> - <input type="time" id="wTt" value="12:00"></span></div>
        <div class="field"><label for="wUntil">${t("wUntilOpt")}</label><input type="date" id="wUntil"></div></div>
      <label class="tgl-row"><input type="checkbox" id="wRev" checked> ${t("wSilenceReviews")}</label>
      <div class="err" id="wErr" role="alert"></div>
      <button class="btn primary" id="wSave">${t("wSave")}</button></div>`;
    const q = (s) => f.querySelector(s);
    const show = () => { const k = f.querySelector('input[name="wKind"]:checked').value; f.querySelectorAll(".wk").forEach((x) => (x.hidden = !x.classList.contains("wk-" + k))); };
    f.querySelectorAll('input[name="wKind"]').forEach((x) => (x.onchange = show));
    q("#wA").value = toLocalInput(Date.now() / 1000); q("#wZ").value = toLocalInput(Date.now() / 1000 + 7 * 86400);
    q("#wDa").value = iso(plus(1)); q("#wDz").value = iso(plus(7));
    const fill = (v) => {
      q("#wName").value = v.name;
      const sv = `${v.scope_kind}:${v.scope_value || ""}`;
      if ([...q("#wScope").options].some((o) => o.value === sv)) q("#wScope").value = sv;
      f.querySelector(`input[name="wKind"][value="${v.kind}"]`).checked = true; show();
      if (v.kind === "once") { q("#wA").value = toLocalInput(v.start); q("#wZ").value = toLocalInput(v.end); }
      if (v.kind === "range") { q("#wDa").value = v.from_date; q("#wDz").value = v.to_date; }
      if (v.kind === "weekly") { f.querySelectorAll('input[name="wDay"]').forEach((c) => (c.checked = v.days.includes(+c.value))); q("#wFt").value = v.from_time; q("#wTt").value = v.to_time; }
    };
    f.querySelectorAll("[data-tpl]").forEach((b) => (b.onclick = () => fill(TPL[b.dataset.tpl])));
    q("#wSave").onclick = async () => {
      const [sk, sv] = q("#wScope").value.split(":");
      const kind = f.querySelector('input[name="wKind"]:checked').value;
      const body = { name: q("#wName").value, scope_kind: sk, scope_value: sv, kind, silence_reviews: q("#wRev").checked };
      if (kind === "once") Object.assign(body, { start: fromLocalInput(q("#wA").value), end: fromLocalInput(q("#wZ").value) });
      if (kind === "range") Object.assign(body, { from_date: q("#wDa").value, to_date: q("#wDz").value });
      if (kind === "weekly") Object.assign(body, { days: [...f.querySelectorAll('input[name="wDay"]:checked')].map((c) => +c.value), from_time: q("#wFt").value, to_time: q("#wTt").value, until_date: q("#wUntil").value });
      const x = await api("/api/rooms/window_save", body);
      if (x.ok) { rooms = x.data; build(); store.fleet && updateBadges(); }
      else q("#wErr").textContent = t("wErr_" + (x.data.error || "net"));
    };
  }

  let first = true, downSig = "", lesTick = 0;
  const unsub = onFleet(() => {
    updateBadges();
    const sig = JSON.stringify(store.fleet?.ops?.down || []);
    if (first && store.fleet) { first = false; downSig = sig; loadRooms(); }
    else if (rooms && sig !== downSig) { downSig = sig; loadRooms(); }     // a switch went down or came back
    else if (rooms) paint();
    if (rooms && ++lesTick % 3 === 0) loadLessons();
  });
  startPolling();
  return () => unsub();
}
