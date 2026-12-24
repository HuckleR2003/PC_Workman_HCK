// Fleet Center, tabs "Inventory" and "Outliers": the hardware of every PC (with CSV), and the
// questions that need history: models side by side, PCs that stand out from their own room,
// availability in school hours. Everything lives in the address, like the status tab.
import { help } from "../help.js";
import { lang, num, roomName, t } from "../i18n.js";
import { api, onFleet, startPolling, store } from "../store.js";
import { esc, refreshTrail, shell, updateBadges } from "../shell.js";
import { replaceQuiet } from "../nav.js";
import { stamp, toCsv } from "../csv.js";
import { shareBar } from "../sharebar.js";

const TABS = [["", "fcTab1"], ["out", "fcTab2"], ["events", "fcTab3"], ["inv", "fcTab4"], ["access", "fcTab5"]];

export function tabsHtml(on) {
  return `<div class="tabs fc-tabs" role="tablist" aria-label="${t("fcCrumb")}">${TABS.map(([k, l]) => (k === "events" || k === "access")
    ? `<span class="tab off" aria-disabled="true" title="${t("nextStep")}">${t(l)}</span>`
    : `<a class="tab ${k === on ? "on" : ""}" role="tab" aria-selected="${k === on}" href="#/fleet${k ? "?tab=" + k : ""}">${t(l)}</a>`).join("")}</div>`;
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
  const content = shell("fleet", t("fcCrumb"), t(tab === "inv" ? "fcTab4" : "fcTab2"));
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
  } else {
    more.innerHTML = `<div class="filters" id="days"></div><div id="outBody"><div class="card"><p class="mini pad">${t("loading")}</p></div></div>`;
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
    return drawOutliers();
  }

  function drawInventory(f) {
    const y = year(), flag = FLAGS[P.get("flag")] ? P.get("flag") : "", q = (P.get("q") || "").toLowerCase();
    const all = f.machines;
    const n = (k) => all.filter((m) => FLAGS[k](m, y)).length;
    document.getElementById("invFlags").innerHTML = `<span class="mini">${t("filter")}</span>` +
      `<span class="chip ${flag ? "" : "on"}" data-flag="">${t("invAll")} · ${all.length}</span>` +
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
  draw();
  return () => unsub();
}

// Every row on screen, the hardware only. The language of the page decides the separator.
export function invCsv(rows, year) {
  const header = [t("pc"), t("room"), t("seat"), t("model"), t("invCpu"), "RAM GB", t("csvDisk"), t("invDisk") + " GB", t("invYear"), t("invAge"), t("connTitle")];
  const data = rows.map((m) => [m.name, roomName(m.room), m.seat, m.model, m.cpu_model, m.ram_gb, m.disk_kind, m.disk_gb, m.year, year - m.year, t("agent_" + m.agent)]);
  return { name: `central_inventory_${stamp()}.csv`, text: toCsv(header, data, lang()), rows: data.length };
}
