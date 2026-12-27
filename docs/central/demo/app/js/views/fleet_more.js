// Fleet Center, tabs "Outliers", "Errors and events", "Inventory" and "Access log": the questions that
// need history (models side by side, PCs that stand out from their own room, availability in school hours),
// every event of every PC with filters, the hardware of every PC, and who opened which PC (admin only).
// Everything lives in the address, like the status tab, and every list exports to CSV.
import { help } from "../help.js";
import { lang, num, roomName, stateLabel, t } from "../i18n.js";
import { api, onFleet, startPolling, store } from "../store.js";
import { esc, refreshTrail, shell, updateBadges } from "../shell.js";
import { replaceQuiet } from "../nav.js";
import { stamp, toCsv } from "../csv.js";
import { shareBar } from "../sharebar.js";
import { dur, when } from "../when.js";

const TABS = [["", "fcTab1"], ["out", "fcTab2"], ["events", "fcTab3"], ["inv", "fcTab4"], ["access", "fcTab5"]];

export function tabsHtml(on) {
  return `<div class="tabs fc-tabs" role="tablist" aria-label="${t("fcCrumb")}">${TABS.map(([k, l]) =>
    `<a class="tab ${k === (on || "") ? "on" : ""}" role="tab" aria-selected="${k === (on || "")}" href="#/fleet${k ? "?tab=" + k : ""}">${t(l)}</a>`).join("")}</div>`;
}

const FLAGS = {
  hdd: (m) => m.disk_kind === "HDD",
  ram8: (m) => m.ram_gb <= 8,
  old: (m, y) => y - m.year >= 6,
};
// columns of the inventory, each one sorts
const INV = {
  pc: { h: "pc", v: (m) => m.id },
  room: { h: "room", v: (m) => roomName(m.room) + String(m.seat).padStart(3, "0"), show: (m) => `${roomName(m.room)}, ${t("seatShort")} ${m.seat}` },
  model: { h: "model", v: (m) => m.model },
  cpu: { h: "invCpu", v: (m) => m.cpu_model },
  ram: { h: "invRam", v: (m) => m.ram_gb, show: (m) => `${m.ram_gb} GB` },
  disk: { h: "invDisk", v: (m) => (m.disk_kind === "HDD" ? 0 : 1) * 10000 + m.disk_gb, show: (m) => `${m.disk_kind} ${m.disk_gb >= 1000 ? m.disk_gb / 1000 + " TB" : m.disk_gb + " GB"}` },
  year: { h: "invYear", v: (m) => m.year },
  age: { h: "invAge", v: (m, y) => y - m.year, show: (m, y) => t("invYears", { n: y - m.year }) },
  conn: { h: "connTitle", v: (m) => ["live", "stale", "offline", "never"].indexOf(m.agent), show: (m) => t("agent_" + m.agent) },
};

export function fleetMoreView(P) {
  const tab = P.get("tab");
  const content = shell("fleet", t("fcCrumb"), t({ inv: "fcTab4", events: "fcTab3", access: "fcTab5" }[tab] || "fcTab2"));
  const query = () => P.toString().replace(/\+/g, "%20");
  const set = (k, v) => { v ? P.set(k, v) : P.delete(k); replaceQuiet("#/fleet?" + query()); refreshTrail(); bar?.refresh(); draw(); };
  let bar = null, rowsNow = [], ins = null;

  content.innerHTML = `<div class="fc">${tabsHtml(tab)}<div id="more"></div></div>`;
  const more = document.getElementById("more");
  const year = () => new Date((store.fleet?.generated_at || Date.now() / 1000) * 1000).getFullYear();

  if (tab === "inv") {
    more.innerHTML = `
      <div class="filters" id="invFlags"></div>
      <div class="filters fc-tools"><input type="search" id="iq" class="fc-search" placeholder="${t("invSearch")}" aria-label="${t("invSearch")}" value="${esc(P.get("q") || "")}"><span class="mini" id="ishown"></span></div>
      <div id="share"></div>
      <div class="card scroll"><table class="tbl sortable" id="itbl"></table></div>
      <p class="mini inv-note">${t("invNote")}</p>`;
    bar = shareBar(document.getElementById("share"), { route: "fleet", query, csv: () => invCsv(rowsNow, year()) });
    const iq = document.getElementById("iq");
    iq.oninput = () => { clearTimeout(iq.t); iq.t = setTimeout(() => set("q", iq.value.trim()), 180); };
  } else if (tab === "events" || tab === "access") {
    more.innerHTML = `
      <p class="mini fc-lead">${t(tab === "events" ? "evLead" : "axLead")}</p>
      <div class="filters" id="lf1"></div><div class="filters" id="lf2"></div>
      <div class="filters fc-tools"><input type="search" id="lq" class="fc-search" placeholder="${t(tab === "events" ? "evSearch" : "axSearch")}" aria-label="${t(tab === "events" ? "evSearch" : "axSearch")}" value="${esc(P.get("q") || "")}"><span class="mini" id="lshown"></span></div>
      <div id="share"></div>
      <div class="card scroll"><table class="tbl" id="ltbl"><tr><td class="empty">${t("loading")}</td></tr></table></div>
      <p class="mini inv-note" id="lnote"></p>`;
    bar = shareBar(document.getElementById("share"), { route: "fleet", query, csv: () => (tab === "events" ? eventsCsv(rowsNow) : accessCsv(rowsNow)) });
    const lq = document.getElementById("lq");
    lq.oninput = () => { clearTimeout(lq.t); lq.t = setTimeout(() => set("q", lq.value.trim()), 180); };
  } else {
    more.innerHTML = `<div class="filters" id="days"></div><div id="outBody"><div class="card"><p class="mini pad">${t("loading")}</p></div></div>`;
  }

  // ---- Errors and events: the events of every PC page, for the whole fleet, from the server (kept a minute there)
  let evData = null, evLoading = 0, axData = null, axErr = null;
  async function loadEvents() {
    const days = [1, 30].includes(+P.get("days")) ? +P.get("days") : 7;
    const r = await api(`/api/fleet_events?days=${days}`);
    evLoading = 0;
    if (r.ok) { evData = r.data; draw(); }
  }
  async function loadAccess() {
    const r = await api("/api/access_log");
    if (r.ok) axData = r.data; else axErr = r.data?.error || "x";
    draw();
  }
  const chips = (el, label, key, opts, cur) => {
    el.innerHTML = `<span class="mini">${label}</span>` + opts.map(([v, l, n]) =>
      `<span class="chip ${cur === v ? "on" : ""}" data-${key}="${v}" role="button" tabindex="0">${l}${n == null ? "" : ` · ${n}`}</span>`).join("");
    el.querySelectorAll(`[data-${key}]`).forEach((c) => { c.onclick = () => set(key, c.dataset[key]); c.onkeydown = (e) => e.key === "Enter" && c.click(); });
  };
  function drawEvents(f) {
    const days = [1, 30].includes(+P.get("days")) ? +P.get("days") : 7;
    chips(document.getElementById("lf1"), t("outPeriod"), "days", [[1, t("evDay")], [7, t("outDays", { n: 7 })], [30, t("outDays", { n: 30 })]].map(([v, l]) => [v === 7 ? "" : String(v), l]), days === 7 ? "" : String(days));
    if (!evData || evData.days !== days) {
      document.getElementById("ltbl").innerHTML = `<tr><td class="empty">${t("loading")}</td></tr>`;
      if (evLoading !== days) { evLoading = days; loadEvents(); }
      return;
    }
    const byName = new Map(f.machines.map((m) => [m.name, m]));
    const grp = ["hardware", "performance", "disk", "network", "system", "restart"].includes(P.get("g")) ? P.get("g") : "";
    const stf = ["crit", "warn"].includes(P.get("st")) ? P.get("st") : "";
    const room = P.get("room") || "", q = (P.get("q") || "").toLowerCase();
    const hwv = (f, v) => (f === "ram_gb" || f === "disk_gb" ? `${v} GB` : String(v));
    const label = (r) => (r.code === "restart" ? t("pcRestart") : r.code === "off" ? t("stOff")
      : r.code === "hw_changed" ? t("hwChanged", { what: t("hwF_" + r.detail.field), was: hwv(r.detail.field, r.detail.was), now: hwv(r.detail.field, r.detail.now) }) + (r.simulated ? ` (${t("simulated")})` : "")
      : t("pn_" + r.code));
    const base = evData.rows.filter((r) => (!room || byName.get(r.pc)?.room === room) && (!q || `${r.pc} ${label(r)}`.toLowerCase().includes(q)));
    const n = (g) => base.filter((r) => r.group === g).length;
    const rooms = [...new Set(f.machines.map((m) => m.room))];
    const el2 = document.getElementById("lf2");
    chips(el2, t("evKind"), "g", [["", t("invAll"), base.length], ...["hardware", "performance", "disk", "network", "system", "restart"].map((g) => [g, t("evG_" + g), n(g)])], grp);
    el2.insertAdjacentHTML("beforeend", `<span class="mini ev-sep">${t("evState")}</span>` + [["", t("invAll")], ["crit", stateLabel("crit")], ["warn", stateLabel("warn")]].map(([v, l]) =>
      `<span class="chip ${stf === v ? "on" : ""}" data-st="${v}" role="button" tabindex="0">${l}</span>`).join("") +
      (rooms.length > 1 ? `<select id="lroom" aria-label="${t("room")}"><option value="">${t("allRooms")}</option>${rooms.map((r) => `<option value="${esc(r)}" ${r === room ? "selected" : ""}>${esc(roomName(r))}</option>`).join("")}</select>` : ""));
    el2.querySelectorAll("[data-st]").forEach((c) => { c.onclick = () => set("st", c.dataset.st); c.onkeydown = (e) => e.key === "Enter" && c.click(); });
    const sel = document.getElementById("lroom");
    if (sel) sel.onchange = () => set("room", sel.value);
    const rows = base.filter((r) => (!grp || r.group === grp) && (!stf || r.state === stf));
    rowsNow = rows.map((r) => ({ ...r, what: label(r), room: byName.get(r.pc)?.room || "" }));
    document.getElementById("lshown").textContent = t("evShown", { n: rows.length, all: evData.total });
    const lasted = (r) => (r.code === "hw_changed" ? (r.end ? t("hwAccepted") : `<button class="btn sm" data-admin data-acc="${esc(r.pc)}|${r.detail.field}" title="${t("hwAcceptTip")}">${t("hwAccept")}</button>`) : r.live ? t("evLiveN", { n: r.live }) : r.end == null ? (r.code === "restart" ? "" : t("pcOngoing", { d: dur(evData.now - r.at) })) : r.end > r.at ? dur(r.end - r.at) : "");
    const shown = rowsNow.slice(0, 400);
    document.getElementById("ltbl").innerHTML = `<tr><th>${t("acWhen")}</th><th>${t("pc")}</th><th>${t("room")}</th><th>${t("evWhat")}</th><th>${t("evLasted")}</th><th>${t("evState")}</th></tr>` +
      (shown.length ? shown.map((r) => `<tr data-pc="${r.pc}" tabindex="0"><td class="num" title="${new Date(r.at * 1000).toLocaleString(lang())}">${when(r.at)}</td><td><b>${r.pc}</b></td><td>${esc(roomName(r.room))}</td>
        <td><span class="ev-g ev-${r.group}"></span>${esc(r.what)}</td><td class="num">${lasted(r)}</td><td>${r.state ? `<span class="pillst ${r.state}">${stateLabel(r.state, r.state === "grey" ? { paired: true } : undefined)}</span>` : ""}</td></tr>`).join("")
        : `<tr><td class="empty" colspan="6">${t("evNone")}</td></tr>`);
    document.getElementById("lnote").textContent = (rowsNow.length > shown.length ? t("evMore", { n: rowsNow.length - shown.length }) + " " : "") + t("evNote");
    const range = days === 1 ? "24h" : days === 30 ? "30d" : "7d";
    document.querySelectorAll("#ltbl [data-acc]").forEach((b) => {
      b.onclick = async (e) => {
        e.stopPropagation();
        const [pc, field] = b.dataset.acc.split("|");
        const r = await api("/api/hardware/accept", { pc, field });
        if (r.ok) { evData = null; draw(); }
      };
      b.onkeydown = (e) => e.stopPropagation();
    });
    document.querySelectorAll("#ltbl tr[data-pc]").forEach((tr) => { tr.onclick = () => (location.hash = `#/pc?name=${tr.dataset.pc}&range=${range}`); tr.onkeydown = (e) => e.key === "Enter" && tr.click(); });
  }

  // ---- Access log: who opened which PC, sign-ins and remote actions (the admin only)
  function drawAccess() {
    const tbl = document.getElementById("ltbl");
    if (axErr) {
      ["lf1", "lf2", "share"].forEach((id) => (document.getElementById(id).innerHTML = ""));
      tbl.innerHTML = `<tr><td class="empty">${t(axErr === "admin_only" ? "axAdminOnly" : "sxErr")}</td></tr>`;
      return;
    }
    if (!axData) return;
    const kinds = { visits: ["pc_opened", "programs_opened"], actions: ["process_closed", "process_refused", "hw_accepted"], signin: ["sign_in", "sign_out", "failed", "failed_code", "2fa_on", "2fa_off", "2fa_reset", "locked", "unlocked"] };
    const k = kinds[P.get("k")] ? P.get("k") : "", who = P.get("who") || "", q = (P.get("q") || "").toLowerCase();
    const people = [...new Set(axData.rows.map((r) => r.who))];
    const base = axData.rows.filter((r) => (!who || r.who === who) && (!q || `${r.who} ${r.pc} ${r.detail} ${t("acEv_" + r.event)}`.toLowerCase().includes(q)));
    chips(document.getElementById("lf1"), t("axKind"), "k", [["", t("invAll"), base.length], ...Object.keys(kinds).map((x) => [x, t("axK_" + x), base.filter((r) => kinds[x].includes(r.event)).length])], k);
    chips(document.getElementById("lf2"), t("acWho"), "who", [["", t("axEveryone")], ...people.map((p) => [p, esc(p)])], who);
    const rows = base.filter((r) => !k || kinds[k].includes(r.event));
    rowsNow = rows;
    document.getElementById("lshown").textContent = t("evShown", { n: rows.length, all: axData.total });
    tbl.innerHTML = `<tr><th>${t("acWhen")}</th><th>${t("acWho")}</th><th>${t("axRole")}</th><th>${t("acWhat")}</th><th>${t("pc")}</th><th>${t("axDetail")}</th></tr>` +
      (rows.length ? rows.map((r) => `<tr class="${r.event.startsWith("failed") || r.event === "process_refused" ? "bad" : ""}"><td class="num" title="${new Date(r.at * 1000).toLocaleString(lang())}">${when(r.at)}</td>
        <td><b>${esc(r.who)}</b></td><td>${t("axRole_" + (r.role === "viewer" ? "viewer" : "admin"))}</td><td>${t("acEv_" + r.event)}</td>
        <td>${r.pc ? `<a href="#/pc?name=${encodeURIComponent(r.pc)}">${esc(r.pc)}</a>` : ""}</td>
        <td>${t("acWhere_" + r.detail).startsWith("acWhere_") ? esc(r.detail) : t("acWhere_" + r.detail)}${r.simulated ? ` <span class="sim-pill">${t("acSimRow")}</span>` : ""}</td></tr>`).join("")
        : `<tr><td class="empty" colspan="6">${t("axNone")}</td></tr>`);
    const ch = axData.chain;
    document.getElementById("lnote").innerHTML = (ch ? `<span class="ax-chain ${ch.ok ? "ok" : "bad"}">${ch.ok ? t("axChainOk", { n: ch.checked }) : t("axChainBad", { at: ch.at ? when(ch.at) : "?" })}</span>
      <span class="mini">${t("axChainHead")} <code title="${esc(ch.head)}">${esc((ch.head || "").slice(0, 16))}</code>${ch.unsealed ? " · " + t("axChainOld", { n: ch.unsealed }) : ""}</span><br>` : "") +
      esc(t("axNote", { m: axData.same_visit_min, n: axData.kept }));
  }

  async function loadInsights() {
    const r = await api(`/api/insights?days=${P.get("days") === "7" ? 7 : 30}`);
    if (r.ok) { ins = r.data; draw(); }
  }

  function draw() {
    const f = store.fleet;
    if (!f) return;
    updateBadges();
    if (tab === "inv") return drawInventory(f);
    if (tab === "events") return drawEvents(f);
    if (tab === "access") return drawAccess();
    return drawOutliers();
  }

  function drawInventory(f) {
    const y = year(), flag = FLAGS[P.get("flag")] ? P.get("flag") : "", q = (P.get("q") || "").toLowerCase();
    const all = f.machines;
    const n = (k) => all.filter((m) => FLAGS[k](m, y)).length;
    document.getElementById("invFlags").innerHTML = `<span class="mini">${t("filter")}</span>` +
      `<span class="chip ${flag ? "" : "on"}" data-flag="" role="button" tabindex="0">${t("invAll")} · ${all.length}</span>` +
      ["hdd", "ram8", "old"].map((k) => `<span class="chip ${flag === k ? "on" : ""}" data-flag="${k}" role="button" tabindex="0" title="${t("invFlagWhy_" + k)}">${t("invFlag_" + k)} · ${n(k)}</span>`).join("") +
      `<span class="mini inv-models">${[...new Set(all.map((m) => m.model))].map((mo) => `${esc(mo)} · ${all.filter((m) => m.model === mo).length}`).join(" &nbsp; ")}</span>`;
    document.querySelectorAll("[data-flag]").forEach((el) => { el.onclick = () => set("flag", el.dataset.flag); el.onkeydown = (e) => e.key === "Enter" && el.click(); });
    let rows = all.filter((m) => !flag || FLAGS[flag](m, y))
      .filter((m) => !q || [m.name, m.model, m.cpu_model, roomName(m.room), `${m.ram_gb} gb`, m.disk_kind, String(m.year)].join(" ").toLowerCase().includes(q));
    const [sk, sd] = (P.get("sort") || "").split(".");
    if (INV[sk]) { const dir = sd === "asc" ? 1 : -1; rows = [...rows].sort((a, b) => { const x = INV[sk].v(a, y), z = INV[sk].v(b, y); return (x < z ? -1 : x > z ? 1 : 0) * dir || a.id - b.id; }); }
    rowsNow = rows;
    document.getElementById("ishown").textContent = t("fcShown", { n: rows.length, all: all.length });
    const th = (k) => `<th data-k="${k}" tabindex="0" aria-sort="${sk === k ? (sd === "asc" ? "ascending" : "descending") : "none"}" class="${sk === k ? sd || "desc" : ""}">${t(INV[k].h)}</th>`;
    const cell = (k, m) => { const c = INV[k]; const v = c.show ? c.show(m, y) : c.v(m, y); return esc(v); };
    const tbl = document.getElementById("itbl");
    tbl.innerHTML = `<tr>${Object.keys(INV).map(th).join("")}</tr>` + (rows.length ? rows.map((m) => `<tr data-pc="${m.name}" tabindex="0" class="${FLAGS.old(m, y) ? "inv-old" : ""}">
      ${Object.keys(INV).map((k) => `<td class="${k === "pc" ? "" : "num"} inv-${k} ${k === "disk" && m.disk_kind === "HDD" ? "hdd" : ""} ${k === "ram" && m.ram_gb <= 8 ? "low" : ""}">${k === "pc" ? `<b>${m.name}</b>` : cell(k, m)}</td>`).join("")}</tr>`).join("")
      : `<tr><td class="empty" colspan="${Object.keys(INV).length}">${t("noRows")}</td></tr>`);
    tbl.querySelectorAll("tr[data-pc]").forEach((tr) => { tr.onclick = () => (location.hash = `#/fleet?pc=${tr.dataset.pc}&from=inv`); tr.onkeydown = (e) => e.key === "Enter" && tr.click(); });
    tbl.querySelectorAll("th[data-k]").forEach((h) => {
      const go = () => { const k = h.dataset.k; set("sort", sk !== k ? `${k}.${k === "pc" || k === "room" || k === "model" || k === "cpu" ? "asc" : "desc"}` : sd === "asc" ? "" : `${k}.asc`); };
      h.onclick = go; h.onkeydown = (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), go());
    });
  }

  function drawOutliers() {
    const days = P.get("days") === "7" ? 7 : 30;
    document.getElementById("days").innerHTML = `<span class="mini">${t("outPeriod")}</span>` +
      [30, 7].map((d) => `<span class="chip ${days === d ? "on" : ""}" data-days="${d}" role="button" tabindex="0">${t("outDays", { n: d })}</span>`).join("") +
      `<span class="mini">${t("outSchool")}</span>`;
    document.querySelectorAll("[data-days]").forEach((el) => (el.onclick = () => { P.set("days", el.dataset.days); if (el.dataset.days === "30") P.delete("days"); replaceQuiet("#/fleet?" + query()); ins = null; loadInsights(); drawOutliers(); }));
    const body = document.getElementById("outBody");
    if (!ins || ins.days !== days) { body.innerHTML = `<div class="card"><p class="mini pad">${t("loading")}</p></div>`; return; }
    const pct = (v) => (v == null ? "-" : num(v, 1) + "%");
    const n2 = (v) => (v == null ? "-" : num(v, v < 10 ? 1 : 0));
    const fl = ins.fleet;
    const worse = new Set(ins.notes.filter((x) => x.kind === "model_worse").map((x) => x.model));
    const mrow = (g, isFleet) => `<tr class="${isFleet ? "tot" : worse.has(g.model) ? "worse" : ""}">
      <td>${isFleet ? `<b>${t("outFleet")}</b>` : `<a href="#/fleet?model=${encodeURIComponent(g.model)}&from=out">${esc(g.model)}</a>`}</td><td class="num">${g.pcs}</td>
      <td class="num">${n2(g.age)}</td><td class="num">${g.hdd}</td><td class="num">${n2(g.ram_gb)} GB</td><td class="num">${n2(g.score)}</td>
      <td class="num">${n2(g.problems_per_pc)}</td><td class="num">${pct(g.avail)}</td></tr>`;
    const notes = ins.notes.map((x) => {
      if (x.kind === "model_worse") return `<li class="warn">${t("outNoteModel", { model: esc(x.model), v: num(x.value, 1), f: num(x.fleet, 1), d: days })}${x.hdd ? " " + t("outNoteModelHdd", { n: x.hdd, pcs: x.pcs }) : ""}</li>`;
      if (x.kind === "hdd") return `<li>${t("outNoteHdd", { n: x.n })} <a href="#/fleet?tab=inv&flag=hdd">${x.pcs.join(", ")} →</a></li>`;
      if (x.kind === "old") return `<li>${t("outNoteOld", { n: x.n })} <a href="#/fleet?tab=inv&flag=old">${x.pcs.join(", ")} →</a></li>`;
      return "";
    }).join("");
    body.innerHTML = `
      <div class="out-grid">
        <div class="card"><div class="card-h"><h2>${t("outModels")} ${help("twins")}</h2><span class="sub">${t("outModelsSub", { n: ins.min_group })}</span></div>
          <div class="scroll"><table class="tbl out-tbl"><tr><th>${t("model")}</th><th>${t("pcs")}</th><th>${t("outAge")}</th><th>HDD</th><th>RAM</th><th>${t("pScore")}</th><th>${t("outProblems", { d: days })}</th><th>${t("outAvail")}</th></tr>
            ${ins.models.map((g) => mrow(g)).join("")}${mrow({ model: "", ...fl }, true)}</table></div>
          ${ins.too_few.length ? `<p class="mini pad">${t("outTooFew", { n: ins.min_group, list: ins.too_few.map((g) => `${esc(g.model)} (${g.pcs})`).join(", ") })}</p>` : ""}
          ${notes ? `<ul class="out-notes">${notes}</ul>` : ""}</div>
        <div class="card"><div class="card-h"><h2>${t("outOdd")}</h2><span class="sub">${t("outOddSub", { d: days })}</span></div>
          ${ins.outliers.length ? `<table class="tbl"><tr><th>${t("pc")}</th><th>${t("room")}</th><th>${t("outProblems", { d: days })}</th><th>${t("outMedian")}</th><th></th></tr>
            ${ins.outliers.map((o) => `<tr><td><b>${o.pc}</b></td><td>${roomName(o.room)}</td><td class="num"><b>${o.problems}</b></td><td class="num">${o.room_median}</td>
              <td><a class="chip" href="#/pc?name=${o.pc}&range=${days === 7 ? "7d" : "30d"}">${t("fullView")} →</a></td></tr>`).join("")}</table>` : `<p class="mini pad">${t("outOddNone")}</p>`}</div>
        <div class="card"><div class="card-h"><h2>${t("outAvailTitle")}</h2><span class="sub">${t("outAvailSub")}</span></div>
          <table class="tbl"><tr><th>${t("room")}</th><th>${t("pcs")}</th><th>${t("outAvail")}</th></tr>
            ${ins.rooms.map((r) => `<tr><td>${roomName(r.room)}</td><td class="num">${r.pcs}</td><td class="num">${pct(r.avail)}</td></tr>`).join("")}
            <tr class="tot"><td><b>${t("outFleet")}</b></td><td class="num">${fl.pcs}</td><td class="num">${pct(fl.avail)}</td></tr></table>
          ${ins.low_avail.length ? `<div class="hist-h"><span>${t("outLow")}</span></div><div class="out-low">${ins.low_avail.map((x) => `<a class="chip" href="#/pc?name=${x.pc}&range=${days === 7 ? "7d" : "30d"}">${x.pc} · ${pct(x.avail)}</a>`).join("")}</div>` : ""}
          <p class="mini pad">${t("outAvailHow")}</p></div>
      </div>`;
  }

  const unsub = onFleet(() => draw());
  startPolling();
  if (tab === "out") loadInsights();
  if (tab === "access") loadAccess();
  draw();
  return () => unsub();
}

export function eventsCsv(rows) {
  const header = [t("acWhen"), t("pc"), t("room"), t("evWhat"), t("evKind"), t("evState"), t("csvEnd")];
  const iso = (s) => (s ? new Date(s * 1000).toISOString().replace("T", " ").slice(0, 19) : "");
  const data = rows.map((r) => [iso(r.at), r.pc, roomName(r.room), r.what + (r.live ? ` (${t("evLiveN", { n: r.live })})` : ""), t("evG_" + r.group), r.state ? stateLabel(r.state, r.state === "grey" ? { paired: true } : undefined) : "", iso(r.end)]);
  return { name: `central_events_${stamp()}.csv`, text: toCsv(header, data, lang()), rows: data.length };
}

export function accessCsv(rows) {
  const header = [t("acWhen"), t("acWho"), t("axRole"), t("acWhat"), t("pc"), t("axDetail")];
  const data = rows.map((r) => [new Date(r.at * 1000).toISOString().replace("T", " ").slice(0, 19), r.who, t("axRole_" + (r.role === "viewer" ? "viewer" : "admin")),
    t("acEv_" + r.event), r.pc, r.detail]);
  return { name: `central_access_log_${stamp()}.csv`, text: toCsv(header, data, lang()), rows: data.length };
}

// Every row on screen, the hardware only. The language of the page decides the separator.
export function invCsv(rows, year) {
  const header = [t("pc"), t("room"), t("seat"), t("model"), t("invCpu"), "RAM GB", t("csvDisk"), t("invDisk") + " GB", t("invYear"), t("invAge"), t("connTitle")];
  const data = rows.map((m) => [m.name, roomName(m.room), m.seat, m.model, m.cpu_model, m.ram_gb, m.disk_kind, m.disk_gb, m.year, year - m.year, t("agent_" + m.agent)]);
  return { name: `central_inventory_${stamp()}.csv`, text: toCsv(header, data, lang()), rows: data.length };
}
