// Problems: what is wrong, who took it, what waits until later. Nothing here changes a PC.
import { help } from "../help.js";
import { reasonText, roomName, shortText, stateLabel, t, todoText } from "../i18n.js";
import { api, onFleet, startPolling, store } from "../store.js";
import { esc, keyClick, setActions, shell, updateBadges } from "../shell.js";
import { dupHref, exportItems } from "../catalog.js";
import { mountHighlighted } from "../review.js";
import { replace } from "../nav.js";
import { contextMenu } from "../ctxmenu.js";
import { dur, fromLocalInput, presets, toLocalInput, when } from "../when.js";

const TABS = ["todo", "taken", "snoozed", "maint", "shown", "resolved", "all"];

export function problemsView(params) {
  const content = shell("problems", t("problems"), t("prTitle"));
  setActions(`<span class="ro-chip">${t("roBuiltin")}</span><span class="mini">${t("acPageHint")}</span>`, [
    { id: "acDup", label: t("acDuplicate"), kind: "primary", href: dupHref("page", "problems"), title: t("acPageDupHint") },
    { id: "acExp", label: t("acExport"), run: () => exportItems([], [{ kind: "page", id: "problems" }], "problems") },
  ]);

  const tab = TABS.includes(params.get("status")) ? params.get("status") : "todo";
  const pcOnly = params.get("pc") || "";
  const room = params.get("room") || "";
  let key = params.get("key") || "";
  let data = null, sig = "", formFor = "";
  const sel = new Set();
  const opened = new Set();               // groups opened into their PCs
  const grouping = () => params.get("grp") !== "0";
  // filters replace the address; opening a problem is a step (Back returns to the list)
  const go = (k, v, step = false) => {
    const p = new URLSearchParams(params); v ? p.set(k, v) : p.delete(k);
    if (k !== "key") p.delete("key");
    const h = "#/problems?" + p.toString(); step ? (location.hash = h) : replace(h);
  };

  content.innerHTML = `
  <div class="pr">
    <div class="tabs pr-tabs" id="tabs" role="tablist" aria-label="${t("prTabs")}"></div>
    <div class="filters" id="filters"></div>
    <div class="pr-hl" id="hlBox"></div>
    <div class="pr-hints" id="hints" hidden></div>
    <div class="pr-pend" id="pend" hidden></div>
    <div class="bulk" id="bulk" hidden></div>
    <div class="fc-grid pr-grid">
      <div class="card scroll"><table class="tbl pr-tbl" id="tbl"></table></div>
      <div class="card pr-det" id="det"><div id="detHead"></div><div id="detForm"></div></div>
    </div>
  </div>`;

  const machine = (pc) => store.fleet?.byName[pc] || { name: pc, uptime_h: 0, room: "", seat: "" };
  const where = (p) => p.group ? `${roomName(p.room)} · ${t("prGroupN", { n: p.group.length })}` : `${roomName(p.room)}, ${t("seat")} ${p.seat}`;
  const rowsFor = () => {
    const list = tab === "resolved" ? data.resolved : tab === "shown" ? data.shown || [] : tab === "all" ? data.problems : data.problems.filter((p) => p.status === tab);
    return list.filter((p) => (!pcOnly || p.pc === pcOnly) && (!room || p.room === room));
  };

  async function load() {
    const r = await api("/api/problems");
    if (!r.ok) return;
    data = r.data;
    render();
  }

  async function act(action, keys, extra = {}) {
    const r = await api("/api/problems/" + action, { keys, ...extra });
    const err = document.getElementById("prErr");
    if (!r.ok) { if (err) err.textContent = t("prErr_" + (r.data.error || "net")); return false; }
    data = r.data; sig = ""; formFor = "";
    if (store.fleet) store.fleet.ops = { ...store.fleet.ops, ...data.counts };
    updateBadges();
    render();
    return true;
  }

  function render() {
    const c = data.counts;
    document.getElementById("tabs").innerHTML = TABS.map((s) => {
      const n = s === "all" ? data.problems.length : c[s];
      return `<button class="tab ${s === tab ? "on" : ""}" role="tab" aria-selected="${s === tab}" data-tab="${s}">${t("prTab_" + s)}${n != null ? `<span class="tn ${s === "todo" && n ? "hot" : ""}">${n}</span>` : ""}</button>`;
    }).join("");
    document.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => go("status", b.dataset.tab === "todo" ? "" : b.dataset.tab)));

    const rooms = [...new Set([...data.problems, ...data.resolved].map((p) => p.room))].sort();
    document.getElementById("filters").innerHTML = `<span class="mini">${t("room")}</span>` +
      `<span class="chip ${room ? "" : "on"}" data-room="">${t("allRooms")}</span>` +
      rooms.map((r) => `<span class="chip ${room === r ? "on" : ""}" data-room="${r}">${roomName(r)}</span>`).join("") +
      (pcOnly ? `<span class="chip on" data-pc="">${t("pc")}: ${esc(pcOnly)} ✕</span>` : "") +
      (tab !== "resolved" && (data.groups || []).length ? `<label class="chip pr-grp"><input type="checkbox" id="grpOn" ${grouping() ? "checked" : ""}> ${t("prGroupSame")}</label>` : "") +
      `<span class="mini pr-note">${t("prNote")}</span>`;
    document.getElementById("grpOn")?.addEventListener("change", (e) => go("grp", e.target.checked ? "" : "0"));
    hints();
    document.querySelectorAll("#filters [data-room]").forEach((el) => { el.onclick = () => go("room", el.dataset.room); keyClick(el); el.setAttribute("aria-pressed", String(el.classList.contains("on"))); });
    pending();
    const pcChip = document.querySelector("#filters [data-pc]"); if (pcChip) pcChip.onclick = () => go("pc", "");

    const rows = rowsFor();
    for (const k of [...sel]) if (!rows.some((p) => p.key === k)) sel.delete(k);
    const s = JSON.stringify([tab, key, [...sel], [...opened], grouping(), Math.floor(data.now / 60), rows.map((p) => [p.key, p.status, p.notes?.length, p.ack?.at, p.snooze?.until, p.life, p.closes_in, p.held])]);
    if (s !== sig) { sig = s; table(rows); }
    bulk();
    if (!rows.some((p) => p.key === key)) key = rows[0]?.key || "";
    detail(rows.find((p) => p.key === key));
  }

  // a threshold that raises far more problems than it needs to: one step up, tried in the preview (never saved here)
  function hints() {
    const el = document.getElementById("hints"), hs = data.hints || [];
    if (tab === "resolved" || !hs.length || store.status?.acting) { el.hidden = true; el.innerHTML = ""; return; }
    el.hidden = false;
    el.innerHTML = hs.map((h) => `<div class="pr-hint"><b>${t("prHintT")}</b> ${t("prHint_" + h.rule, { before: h.before, after: h.after, now: h.now, try: h.try, d: h.days })}
      <a class="btn sm" href="#/central?sec=alerts&try=${h.key}-${h.try}">${t("prHintTry")} →</a></div>`).join("");
  }

  // readings that crossed a threshold but have not lasted long enough to count as a problem
  function pending() {
    const el = document.getElementById("pend"), ps = (data.pending || []).filter((p) => (!pcOnly || p.pc === pcOnly) && (!room || p.room === room));
    if (tab === "resolved" || !ps.length) { el.hidden = true; el.innerHTML = ""; return; }
    el.hidden = false;
    const c = Math.round((data.timing?.confirm_s || 0));
    el.innerHTML = `<span class="pp-h">${t("prPending", { n: ps.length })}</span>` +
      ps.slice(0, 6).map((p) => `<a class="chip" href="#/fleet?pc=${p.pc}&from=pr" title="${esc(reasonText(p.issue, machine(p.pc)))}">${p.pc}: ${shortText(p.issue, machine(p.pc))} · ${t("prOpensIn", { s: p.opens_in })}</a>`).join("") +
      `<span class="mini">${t("prPendingWhy", { c })} ${help("hyst")} <a href="#/central">${t("centralSettings")} →</a></span>`;
  }

  function lifeChip(p) {
    if (p.life === "recovering") return ` <span class="pst rec" title="${t("prRecoveringWhy")}">${t("prRecovering", { s: p.closes_in })}</span>`;
    if (p.life === "nodata") return ` <span class="pst nodata" title="${t("prNoDataWhy")}">${t("prNoData")}</span>`;
    if (p.held) return ` <span class="pst held" title="${t("prHeldWhy")}">${t("prHeld")}</span> ${help("hyst")}`;
    return "";
  }

  function statusChip(p) {
    return statusOnly(p) + lifeChip(p);
  }

  function statusOnly(p) {
    if (p.status === "taken") return `<span class="pst taken" title="${esc(p.ack.comment || "")}">${t("prTakenBy", { by: p.ack.by })}${p.ack.comment ? `: <i>${esc(p.ack.comment)}</i>` : ""}</span>`;
    if (p.status === "snoozed") return `<span class="pst snoozed">${t("prSnoozedUntil", { at: when(p.snooze.until) })}</span>`;
    if (p.status === "maint") return `<span class="pst maint">${t("prInMaint")}</span>`;
    return `<span class="pst todo">${t("prTab_todo")}</span>`;
  }

  function table(rows) {
    const tbl = document.getElementById("tbl");
    if (!rows.length) {
      tbl.innerHTML = `<tr><td class="empty pr-empty">${t(tab === "todo" ? "prEmptyTodo" : tab === "shown" ? "prEmptyShown" : "prEmpty")}</td></tr>`;
      return;
    }
    if (tab === "resolved") {
      tbl.innerHTML = `<tr><th>${t("state")}</th><th>${t("pc")}</th><th>${t("prWhat")}</th><th>${t("prStarted")}</th><th>${t("prResolved")}</th><th>${t("prLasted")}</th></tr>` +
        rows.map((p) => `<tr data-key="${p.key}" tabindex="0" class="${p.key === key ? "sel" : ""}"><td><span class="pillst ${p.severity}">${stateLabel(p.severity)}</span></td>
          <td><b>${p.pc}</b><small class="sub2">${roomName(p.room)}</small></td><td>${shortText(p.issue, machine(p.pc))}</td>
          <td class="num">${when(p.since_at)}</td><td class="num">${when(p.resolved_at)}</td><td class="num">${dur(p.resolved_at - p.since_at)}${p.taken_by ? `<small class="sub2">${t("prTakenBy", { by: p.taken_by })}</small>` : ""}</td></tr>`).join("");
    } else {
      const all = rows.filter((p) => p.status !== "maint");
      // the same problem on three or more PCs of one room: one row that opens into its PCs
      const inGroup = {};
      if (grouping()) for (const g of data.groups || []) for (const k of g.keys) inGroup[k] = g;
      const shown = new Set(rows.map((p) => p.key));
      const done = new Set();
      const lines = [];
      for (const p of rows) {
        const g = inGroup[p.key];
        if (!g) { lines.push(p); continue; }
        if (done.has(g.id)) continue;
        done.add(g.id);
        const mine = rows.filter((q) => inGroup[q.key] === g);
        if (mine.length < 3) { lines.push(...mine); continue; }
        lines.push({ groupRow: g, members: mine });
        if (opened.has(g.id)) lines.push(...mine.map((q) => ({ ...q, member: true })));
      }
      const groupRow = (g, ms) => `<tr class="pr-grow st-${ms.some((q) => q.status === "todo") ? "todo" : "taken"}" data-grp="${esc(g.id)}" tabindex="0" aria-expanded="${opened.has(g.id)}">
          <td class="ck"><input type="checkbox" data-gck="${esc(g.id)}" aria-label="${t("prGroupSel", { n: ms.length })}" ${ms.every((q) => sel.has(q.key)) ? "checked" : ""}></td>
          <td><span class="pillst ${g.severity}">${stateLabel(g.severity)}</span></td>
          <td><b>${t("prGroupPcs", { n: ms.length })}</b><small class="sub2">${roomName(g.room)}</small></td>
          <td class="why"><b class="what">${t("code_" + g.code)}</b> ${t("prSameWhy", { list: ms.map((q) => q.pc).join(", ") })}</td>
          <td class="num">${g.since_at ? when(g.since_at) : ""}</td>
          <td><span class="pst todo">${t("prGroupTodo", { n: ms.filter((q) => q.status === "todo").length, of: ms.length })}</span></td>
          <td><span class="grp-car" aria-hidden="true">${opened.has(g.id) ? "▾" : "▸"}</span></td></tr>`;
      tbl.innerHTML = `<tr><th class="ck"><input type="checkbox" id="ckAll" aria-label="${t("prSelectAll")}" ${all.length && all.every((p) => sel.has(p.key)) ? "checked" : ""}></th>
        <th>${t("state")}</th><th>${t("pc")}</th><th>${t("prWhat")}</th><th>${t("prStarted")}</th><th>${t("prStatus")}</th><th></th></tr>` +
        lines.map((p) => { if (p.groupRow) return groupRow(p.groupRow, p.members); const m = machine(p.pc); return `<tr data-key="${p.key}" tabindex="0" class="${p.key === key ? "sel" : ""} st-${p.status}${p.member ? " pr-member" : ""}">
          <td class="ck">${p.status === "maint" ? "" : `<input type="checkbox" data-ck="${p.key}" aria-label="${t("prSelect", { pc: p.pc })}" ${sel.has(p.key) ? "checked" : ""}>`}</td>
          <td><span class="pillst ${p.severity}">${stateLabel(p.severity)}</span></td>
          <td><b>${p.pc}</b><small class="sub2">${where(p)}</small></td>
          <td class="why"><b class="what">${shortText(p.issue, m)}</b> ${reasonText(p.issue, m)}${p.returns ? ` <span class="pst back" title="${t("prBackWhy")}">${t("prBack", { n: p.returns })}</span>` : ""}</td>
          <td class="num">${when(p.since_at)}<small class="sub2">${t("prFor", { d: dur(data.now - p.since_at) })}</small></td>
          <td>${statusChip(p)}</td>
          <td><button class="more" data-more="${p.key}" aria-label="${t("prMore", { pc: p.pc })}">⋯</button></td></tr>`; }).join("");
      const ckAll = document.getElementById("ckAll");
      ckAll.onclick = (e) => { e.stopPropagation(); all.forEach((p) => (ckAll.checked ? sel.add(p.key) : sel.delete(p.key))); sig = ""; render(); };
      tbl.querySelectorAll("[data-ck]").forEach((c) => (c.onclick = (e) => { e.stopPropagation(); c.checked ? sel.add(c.dataset.ck) : sel.delete(c.dataset.ck); sig = ""; render(); }));
      tbl.querySelectorAll("[data-more]").forEach((b) => (b.onclick = (e) => { e.stopPropagation(); const r = b.getBoundingClientRect(); menu(b.dataset.more, r.left, r.bottom + 4); }));
      tbl.querySelectorAll("[data-gck]").forEach((c) => (c.onclick = (e) => {
        e.stopPropagation();
        const g = (data.groups || []).find((x) => x.id === c.dataset.gck);
        if (g) g.keys.filter((k) => shown.has(k)).forEach((k) => (c.checked ? sel.add(k) : sel.delete(k)));
        sig = ""; render();
      }));
      tbl.querySelectorAll("tr[data-grp]").forEach((tr) => {
        const flip = () => { const id = tr.dataset.grp; opened.has(id) ? opened.delete(id) : opened.add(id); sig = ""; render(); };
        tr.onclick = (e) => { if (!e.target.closest(".ck")) flip(); };
        tr.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); flip(); } };
      });
    }
    tbl.querySelectorAll("tr[data-key]").forEach((tr) => {
      tr.onclick = () => { if (tr.dataset.key !== key) { key = tr.dataset.key; go("key", key, true); } };
      tr.onkeydown = (e) => { if (e.key === "Enter") tr.click(); };
      tr.oncontextmenu = (e) => { if (tab === "resolved") return; e.preventDefault(); menu(tr.dataset.key, e.clientX, e.clientY); };
    });
  }

  function menu(k, x, y) {
    const p = data.problems.find((q) => q.key === k);
    if (!p) return;
    const ps = presets();
    contextMenu(x, y, [
      { label: t("ctxOpen"), run: () => go("key", k, true) },
      p.status === "taken" ? { label: t("prRelease"), run: () => act("release", [k]) } : { label: t("prTake"), run: () => act("take", [k]) },
      p.status === "snoozed" ? { label: t("prUnsnooze"), run: () => act("unsnooze", [k]) } : { label: t("prSnoozeTo", { x: ps[0].label }), run: () => act("snooze", [k], { until: ps[0].at }) },
      p.status === "snoozed" ? null : { label: t("prSnoozeTo", { x: ps[1].label }), run: () => act("snooze", [k], { until: ps[1].at }) },
      "-",
      p.group ? null : { label: t("openInFleet"), run: () => (location.hash = `#/fleet?pc=${p.pc}&from=pr`) },
      { label: t("showOnMap"), run: () => (location.hash = `#/rooms?room=${p.room}&pc=${p.pc}`) },
    ].filter(Boolean));
  }

  function bulk() {
    const el = document.getElementById("bulk");
    if (!sel.size || tab === "resolved") { el.hidden = true; el.innerHTML = ""; return; }
    if (el.dataset.n === String(sel.size) && !el.hidden) return;   // keep what is typed in the comment
    el.dataset.n = sel.size;
    const ps = presets();
    el.hidden = false;
    el.innerHTML = `<b>${t("prSelected", { n: sel.size })}</b>
      <input id="bulkC" maxlength="300" placeholder="${t("prBulkComment")}" aria-label="${t("prBulkComment")}">
      <button class="btn primary" id="bTake">${t("prTakeAll")}</button>
      <button class="btn" id="bSnz">${t("prSnoozeTo", { x: ps[1].label })}</button>
      <button class="btn" id="bClr">${t("prClear")}</button>`;
    const c = () => document.getElementById("bulkC").value;
    document.getElementById("bTake").onclick = async () => { if (await act("take", [...sel], { comment: c() })) { sel.clear(); el.dataset.n = ""; render(); } };
    document.getElementById("bSnz").onclick = async () => { if (await act("snooze", [...sel], { until: ps[1].at, comment: c() })) { sel.clear(); el.dataset.n = ""; render(); } };
    document.getElementById("bClr").onclick = () => { sel.clear(); el.dataset.n = ""; sig = ""; render(); };
  }

  function detail(p) {
    const head = document.getElementById("detHead"), form = document.getElementById("detForm");
    if (!p) {
      head.innerHTML = `<div class="card-h"><h2>${t("prTitle")}</h2></div><div class="det"><p class="mini">${t(tab === "todo" ? "prEmptyTodo" : "prPick")}</p>
        <p class="mini">${t("prHowItWorks")}</p></div>`;
      form.innerHTML = ""; formFor = "";
      return;
    }
    const m = machine(p.pc);
    const resolved = tab === "resolved";
    const notes = (p.notes || []).map((n) => `<li class="k-${n.kind}"><time>${when(n.at)}</time><b>${n.by === "Central" ? "Central" : esc(n.by)}</b> ${t("note_" + n.kind, { at: when(n.until) })}${n.text ? `<q>${esc(n.text)}</q>` : ""}</li>`).join("");
    head.innerHTML = `<div class="card-h"><h2>${p.pc}</h2><span class="pillst ${p.severity}">${stateLabel(p.severity)}</span>
      <div class="right">${p.group ? `<a class="chip" href="#/rooms?room=${p.room}">${t("showOnMap")}</a>` : `<a class="chip" href="#/fleet?pc=${p.pc}&from=pr">${t("openInFleet")} →</a><a class="chip" href="#/rooms?room=${p.room}&pc=${p.pc}">${t("showOnMap")}</a>`}</div></div>
      <div class="det">
        <div class="mini">${p.group ? where(p) : `${roomName(p.room)}, ${t("seat")} ${p.seat ?? m.seat}`} · ${t("prStartedAt", { at: when(p.since_at) })} · ${resolved ? t("prResolvedAt", { at: when(p.resolved_at) }) : t("prFor", { d: dur(data.now - p.since_at) })}</div>
        <p class="pr-reason">${reasonText(p.issue, m)}</p>
        ${p.group ? `<div class="pr-group"><b>${t("prGroupWho", { n: p.group.length })}</b><div>${p.group.map((n) => `<a class="chip" href="#/fleet?pc=${n}&from=pr">${n}</a>`).join("")}</div><p class="mini">${t("prGroupWhy", { n: p.group.length })}</p></div>` : ""}
        <div class="todo"><b>${t("whatToDo")}</b><p>${todoText(p.issue, m)}</p></div>
        ${p.life && p.life !== "open" || p.held ? `<p class="mini pr-life">${t(p.life === "recovering" ? "prRecoveringWhy" : p.life === "nodata" ? "prNoDataWhy" : "prHeldWhy")}</p>` : ""}
        ${resolved ? "" : `<div class="pr-st">${statusChip(p)}</div>`}
        <div class="hist-h"><span>${t("prHistory")}</span></div>
        <ol class="tl"><li class="k-open"><time>${when(p.since_at)}</time><b>Central</b> ${t("note_open")}</li>${notes}
          ${resolved ? `<li class="k-resolved"><time>${when(p.resolved_at)}</time><b>Central</b> ${t("note_resolved")}</li>` : ""}</ol>
      </div>`;
    if (resolved || p.status === "maint") {
      form.innerHTML = p.status === "maint" ? `<div class="det"><p class="mini">${t("prMaintHint")} <a href="#/rooms?room=${p.room}">${t("rmOpenRoom")} →</a></p></div>` : "";
      formFor = ""; return;
    }
    if (formFor !== p.key) {
      formFor = p.key;
      const ps = presets();
      form.innerHTML = `<div class="pr-form">
        <label for="cmt" class="sr">${t("prComment")}</label>
        <textarea id="cmt" rows="2" maxlength="300" placeholder="${t("prCommentPh")}"></textarea>
        <div class="pr-btns"><button class="btn primary" id="take"></button><button class="btn" id="snz" aria-expanded="false" aria-controls="snzBox"></button><button class="btn" id="addc">${t("prAddComment")}</button></div>
        <div class="snz-box" id="snzBox" hidden>
          ${ps.map((x) => `<button class="opt" data-at="${x.at}">${x.label}<small>${when(x.at)}</small></button>`).join("")}
          <span class="snz-own"><input type="datetime-local" id="snzAt" value="${toLocalInput(ps[1].at)}" aria-label="${t("prOwnTime")}"><button class="btn" id="snzGo">${t("prSnooze")}</button></span>
        </div>
        <div class="err" id="prErr" role="alert"></div></div>`;
      const cm = () => document.getElementById("cmt").value;
      const done = (ok) => { if (ok) document.getElementById("cmt").value = ""; };
      document.getElementById("take").onclick = async () => { const cur = data.problems.find((q) => q.key === formFor); done(await act(cur?.status === "taken" ? "release" : "take", [formFor], { comment: cm() })); };
      document.getElementById("snz").onclick = async () => {
        const cur = data.problems.find((q) => q.key === formFor);
        if (cur?.status === "snoozed") return done(await act("unsnooze", [formFor], { comment: cm() }));
        const box = document.getElementById("snzBox"); box.hidden = !box.hidden;
        document.getElementById("snz").setAttribute("aria-expanded", String(!box.hidden));
      };
      form.querySelectorAll("[data-at]").forEach((b) => (b.onclick = async () => done(await act("snooze", [formFor], { until: Number(b.dataset.at), comment: cm() }))));
      document.getElementById("snzGo").onclick = async () => done(await act("snooze", [formFor], { until: fromLocalInput(document.getElementById("snzAt").value), comment: cm() }));
      document.getElementById("addc").onclick = async () => done(await act("comment", [formFor], { comment: cm() }));
      document.getElementById("cmt").onkeydown = (e) => { if (e.key === "Enter" && e.ctrlKey) document.getElementById("take").click(); };
    }
    document.getElementById("take").textContent = p.status === "taken" ? t("prRelease") : t("prTake");
    document.getElementById("snz").textContent = p.status === "snoozed" ? t("prUnsnooze") : t("prSnooze") + " ▾";
  }

  const unsub = onFleet(() => load());
  const unHl = mountHighlighted(document.getElementById("hlBox"), { limit: 4 });
  startPolling();
  if (!store.fleet) load();
  return () => { unsub(); unHl(); };
}
