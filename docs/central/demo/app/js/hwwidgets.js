// Widgets of the Performance, Hardware and Info tabs.
//   perfhex  the group's PCs coloured by a performance rating (how each compares with the others),
//            the PCs that are outdated next to the rest named in words, and right under the comb
//            the most common component models (model, PCs, share, rating) with "Show all"
//   models   the same model list on its own
//   hwhex    component states as hexagons: CPU temperature, SMART of every disk, fans, power
//   info     system, model, serial, Windows and its support, boot time, cores, RAM, processes and programs,
//            disks with serials, network
// A sensor Windows cannot read is shown as missing (dashed), never as zero or as OK.
import { reasonText, roomName, shortText, stateLabel, t } from "./i18n.js";
import { api, store } from "./store.js";
import { esc } from "./shell.js";
import { Honeycomb } from "./honeycomb.js";
import { honestLine, machinesFor, setHonest } from "./widgets.js";
import { simBadge } from "./simbadge.js";

export const HW_TYPES = new Set(["perfhex", "models", "hwhex", "info", "disks", "pccard"]);
const lang = () => document.documentElement.lang || "en";
const num = (v, d = 1) => Number(v).toLocaleString(lang(), { maximumFractionDigits: d });

// details of a group's PCs from the server, kept 30 s per group (the inventory changes slowly)
const cache = new Map();
export function hardwareFor(names, done) {
  const key = [...names].sort().join(",");
  if (!key) return { pcs: {}, rating: {}, models: [], best: {} };
  const hit = cache.get(key);
  if (hit?.data && Date.now() - hit.at < 30000) return hit.data;
  if (!hit?.loading) {
    cache.set(key, { ...(hit || {}), loading: true });
    api(`/api/hardware?pcs=${encodeURIComponent(key)}`).then((r) => {
      cache.set(key, { at: Date.now(), data: r.ok ? r.data : hit?.data || null });
      done?.();
    });
  }
  return hit?.data || null;
}

export function whyText(w, d, best) {
  if (w[0] === "cpu") return t("pfWhyCpu", { x: num(w[1]) });
  if (w[0] === "ram") return t("pfWhyRam", { gb: w[1], max: w[2] });
  if (w[0] === "hdd") return t("pfWhyHdd");
  if (w[0] === "age") return t("pfWhyAge", { y: d?.year ?? "", best: best?.year ?? "" });
  if (w[0] === "os") return t("pfWhyOs", { os: w[1] });
  return "";
}
const PART = (p) => t("pfPart_" + p);
// the same reasons in a few words, for the line above the comb
export function whyShort(w, d) {
  if (w[0] === "cpu") return t("pfWhyS_cpu", { x: num(w[1]) });
  if (w[0] === "ram") return t("pfWhyS_ram", { gb: w[1] });
  if (w[0] === "hdd") return "HDD";
  if (w[0] === "age") return t("pfWhyS_age", { y: d?.year ?? "" });
  return "";
}

function modelsHtml(models, n, open) {
  if (!models?.length) return `<p class="empty mini">${t("wEmptyNone")}</p>`;
  const rows = open ? models : models.slice(0, n);
  const band = (s) => (s >= 85 ? "a" : s >= 65 ? "b" : s >= 45 ? "c" : "d");
  return `<table class="ml"><thead><tr><th>${t("mlModel")}</th><th class="num">${t("mlPcs")}</th><th>${t("mlShare")}</th><th class="num">${t("mlScore")}</th></tr></thead><tbody>
    ${rows.map((o) => `<tr title="${esc(o.pcs.join(", "))}"><td><span class="ml-part">${PART(o.part)}</span>${esc(o.model)}</td><td class="num">${o.count}</td>
      <td><span class="ml-bar"><i style="width:${o.share}%"></i></span><span class="num">${o.share}%</span></td><td class="num"><span class="ml-sc pr-${band(o.score)}">${o.score}</span></td></tr>`).join("")}</tbody></table>
    ${models.length > n ? `<button type="button" class="linkbtn ml-more" aria-expanded="${open}">${open ? t("mlLess") : t("mlMore", { n: models.length })}</button>` : ""}`;
}

function perfTip(m, d, r, best) {
  if (!r) return `<b>${m.name}</b><br>${t("pfNoData")}`;
  return `<b>${m.name}</b> · ${esc(roomName(m.room))}<br><b class="num">${r.score}</b> / 100 · ${t("pfBand_" + r.band)}${r.outdated ? ` · <b class="pf-o">${t("pfOutdated")}</b>` : ""}
    <div class="pf-tp">${["cpu", "gpu", "ram", "disk", "age"].map((k) => `<span>${PART(k)}</span><i><b style="width:${r.parts[k]}%"></b></i><em class="num">${r.parts[k]}</em>`).join("")}</div>
    <small>${esc(d.cpu)} · ${esc(d.gpu)} · ${d.ram_gb} GB · ${esc(d.disks[0].model)} (${d.disks[0].bus.toUpperCase()}) · ${d.year}</small>
    ${r.why.length ? `<small class="pf-why">${r.why.map((w) => esc(whyText(w, d, best))).join("; ")}</small>` : ""}`;
}

export function makeHwItem(item, def, env, el, body, sub) {
  const cfg = item.cfg || {};
  const vars = () => env.vars() || {};
  const w = { item, el, update: () => {}, destroy: () => {} };
  const redraw = () => w.update(store.fleet, true);
  const combs = [];
  w.destroy = () => combs.forEach((c) => c.destroy());

  if (item.type === "perfhex" || item.type === "models") {
    const withHex = item.type === "perfhex", withList = item.type === "models" || cfg.list !== false;
    let open = false, data = null, ms = [];
    body.innerHTML = withHex
      ? `<div class="pf"><div class="pf-top"><p class="pf-call"></p><div class="pf-leg">${["a", "b", "c", "d"].map((b) => `<span><i class="pr-${b}"></i>${t("pfBand_" + b)}</span>`).join("")}<span class="mini">${t("pfScale")}</span></div></div>
          <div class="pf-hc"></div>${withList ? `<div class="pf-list"></div>` : ""}</div>`
      : `<div class="pf pf-only"><div class="pf-list"></div></div>`;
    const list = body.querySelector(".pf-list");
    list?.addEventListener("click", (e) => { if (e.target.closest(".ml-more")) { open = !open; drawList(); } });
    const drawList = () => { if (list) list.innerHTML = modelsHtml(data?.models, cfg.n || 4, open); };
    const hc = withHex ? new Honeycomb(body.querySelector(".pf-hc"), { bars: false, maxW: 92, gap: 6,
      tooltip: (tile) => perfTip(tile.m, data?.pcs[tile.name], data?.rating[tile.name], data?.best),
      onClick: (tile) => (location.hash = `#/pc?name=${encodeURIComponent(tile.name)}`) }) : null;
    if (hc) combs.push(hc);
    w.update = (f) => {
      if (!f) return;
      ms = machinesFor(item, def, f, vars());
      sub.textContent = t("inGroup", { n: ms.length });
      setHonest(el, honestLine(ms, cfg, "count") + " · " + t("pfHonest"));
      data = hardwareFor(ms.map((m) => m.name), redraw);
      if (!data) { if (list) list.innerHTML = `<p class="empty mini">${t("wLoading")}</p>`; return; }
      drawList();
      if (!hc) return;
      hc.render(ms.map((m) => {
        const r = data.rating[m.name];
        return { key: m.name, name: m.name, m, st: r ? `pr-${r.band}${r.outdated ? " pr-out" : ""}` : "grey",
          label: r ? (r.outdated ? t("pfOutdatedShort", { s: r.score }) : String(r.score)) : t("pfNoData") };
      }));
      const out = ms.filter((m) => data.rating[m.name]?.outdated);
      const call = body.querySelector(".pf-call");
      call.classList.toggle("none", !out.length);
      call.innerHTML = out.length
        ? `<b>${t("pfOutTitle")}</b> ${out.slice(0, 3).map((m) => `<a href="#/pc?name=${m.name}">${m.name}</a>: ${data.rating[m.name].why.filter((x) => x[0] !== "os").map((x) => esc(whyShort(x, data.pcs[m.name]))).join(", ")}`).join(" · ")}${out.length > 3 ? ` · ${t("pfOutMore", { n: out.length - 3 })}` : ""}`
        : t("pfNoneOut");
    };
    return w;
  }

  if (item.type === "hwhex") {
    const SECTIONS = ["temp", "disk", "fan", "power", "off"];
    body.innerHTML = `<div class="hw">${SECTIONS.map((s) => `<section class="hw-s" data-s="${s}"><h3>${t("hwSec_" + s)}</h3><p class="hw-n mini"></p><div class="hw-hc"></div></section>`).join("")}</div>`;
    const tips = {};
    const hcs = Object.fromEntries(SECTIONS.map((s) => {
      const hc = new Honeycomb(body.querySelector(`[data-s="${s}"] .hw-hc`), { bars: false, maxW: 64, gap: 5,
        tooltip: (tile) => tips[tile.key] || "", onClick: (tile) => (location.hash = `#/pc?name=${encodeURIComponent(tile.pc)}`) });
      combs.push(hc);
      return [s, hc];
    }));
    w.update = (f) => {
      if (!f) return;
      const ms = machinesFor(item, def, f, vars());
      sub.textContent = t("inGroup", { n: ms.length });
      setHonest(el, honestLine(ms, cfg, "count") + " · " + t("hwHonest") + (hardwareFor(ms.map((m) => m.name))?.simulated ? " " + simBadge("sensors", { compact: true }) : ""));
      const data = hardwareFor(ms.map((m) => m.name), redraw);
      const tiles = { temp: [], disk: [], fan: [], power: [], off: [] };
      const add = (s, key, pc, name, st, label, tip) => { tiles[s].push({ key, pc, name, st, label }); tips[key] = tip; };
      for (const m of ms) {
        const d = data?.pcs[m.name], on = m.paired && m.online !== false && !m.outside_plan;
        const off = !m.paired || m.outside_plan ? t("pfNoData") : t("stOff");
        add("temp", m.name + ":t", m.name, m.name, on ? m.categories.temp || "ok" : "grey", on ? `${m.cpu_temp} °C` : off,
          `<b>${m.name}</b> · ${t("hwSec_temp")}<br>${on ? `<b class="num">${m.cpu_temp} °C</b> · ${t("hwNormal", { v: m.cpu_temp_normal })}` : off}`);
        if (d) {
          d.disks.forEach((k) => add("disk", `${m.name}:${k.letter}`, m.name, `${m.name}\u00a0${k.letter[0]}`, k.smart === "ok" ? "ok" : k.smart, k.smart === "ok" ? "SMART OK" : t("hwRealloc", { n: k.reallocated }),
            `<b>${m.name} ${k.letter}</b> · ${esc(k.model)} (${k.bus.toUpperCase()}, ${k.size_gb >= 1000 ? k.size_gb / 1000 + " TB" : k.size_gb + " GB"})<br>${k.smart === "ok" ? t("hwSmartOk") : t("hwSmartWarn", { n: k.reallocated })}<br>
             <small>${t("hwHours", { n: num(k.hours, 0) })}${k.wear != null ? ` · ${t("hwWear", { n: k.wear })}` : ""} · ${t("hwSerial")}: ${esc(k.serial)}</small>`));
          // one hexagon per PC: the worst of its fans, every fan listed in the tooltip
          const fans = d.fans.map((fan) => {
            const rpm = on ? (fan.name === "cpu" ? m.fan_rpm ?? fan.rpm : fan.rpm) : null;
            return { name: fan.name, rpm, miss: fan.rpm == null && (fan.name !== "cpu" || m.fan_rpm == null) };
          });
          const read = fans.filter((x) => !x.miss), hot = ["warn", "crit"].includes(m.categories.temp);
          const stop = on && d.fans.some((x) => x.stopped);               // a fan reads 0 rpm: it stopped, not a missing sensor
          const main = read.find((x) => x.name === "cpu") || read[0];
          add("fan", m.name + ":f", m.name, m.name, !on ? "grey" : !read.length ? "miss" : stop ? "crit" : hot ? "warn" : "ok",
            !on ? off : !read.length ? t("noSensorShort") : stop ? t("hwFanStopShort") : `${num(main.rpm, 0)} rpm`,
            `<b>${m.name}</b>${fans.map((x, k) => `<br>${t("hwFan_" + x.name)}: ${!on ? off : x.miss ? t("hwMissFan") : d.fans[k].stopped ? `<b class="hn-crit">${t("hwFanStop")}</b>` : `<b class="num">${num(x.rpm, 0)} rpm</b>`}`).join("")}${on && read.length && hot ? `<br>${t("hwFanHigh")}` : ""}`);
          const u = d.unexpected_30d;
          add("off", m.name + ":o", m.name, m.name, u == null ? "grey" : u >= 6 ? "crit" : u >= 4 ? "warn" : "ok", u == null ? t("pfNoData") : t("hwOffN", { n: u }),
            `<b>${m.name}</b> · ${t("hwSec_off")}<br>${u == null ? t("pfNoData") : t("hwOffTip", { n: u })}`);
          const p = d.power;
          add("power", m.name + ":p", m.name, m.name, p.state === "missing" ? "miss" : p.state, p.kind === "battery" ? `${p.health}%` : t("noSensorShort"),
            `<b>${m.name}</b> · ${t("hwPower_" + p.kind)}<br>${p.kind === "battery" ? `${t("hwBattery", { n: p.health })} · ${t("hwCycles", { n: p.cycles })}` : t("hwMissPower_" + p.kind)}`);
        } else if (data) {
          ["disk", "fan", "power", "off"].forEach((s) => add(s, `${m.name}:${s}`, m.name, m.name, "grey", t("pfNoData"), `<b>${m.name}</b><br>${t("pfNoData")}`));
        }
      }
      for (const s of SECTIONS) {
        hcs[s].render(tiles[s]);
        const c = tiles[s].reduce((a, x) => ((a[x.st] = (a[x.st] || 0) + 1), a), {});
        body.querySelector(`[data-s="${s}"] .hw-n`).innerHTML = !data && s !== "temp" ? t("wLoading")
          : [["ok", "hwOk"], ["warn", "hwWarn"], ["crit", "hwCrit"], ["miss", "hwMiss"], ["grey", "hwGrey"]].filter(([k]) => c[k]).map(([k, l]) => `<span class="hn-${k}">${t(l, { n: c[k] })}</span>`).join(" · ");
      }
    };
    return w;
  }

  if (item.type === "disks") return disksItem(item, def, env, el, body, sub, w);
  if (item.type === "pccard") return cardItem(item, def, env, el, body, sub, w);

  if (item.type === "info") {
    let sort = "name";
    body.innerHTML = `<div class="inf"><p class="inf-os mini"></p><div class="inf-wrap"></div></div>`;
    body.addEventListener("click", (e) => {
      const th = e.target.closest("th[data-k]");
      if (th) { sort = th.dataset.k; redraw(); return; }
      const tr = e.target.closest("tr[data-pc]");
      if (tr && !e.target.closest("a")) location.hash = `#/pc?name=${encodeURIComponent(tr.dataset.pc)}`;
    });
    w.update = (f) => {
      if (!f) return;
      const ms = machinesFor(item, def, f, vars());
      sub.textContent = t("inGroup", { n: ms.length });
      setHonest(el, honestLine(ms, cfg, "count") + " · " + t("infHonest") + (hardwareFor(ms.map((m) => m.name))?.simulated ? " " + simBadge("inventory", { compact: true }) : ""));
      const data = hardwareFor(ms.map((m) => m.name), redraw);
      if (!data) { body.querySelector(".inf-wrap").innerHTML = `<p class="empty">${t("wLoading")}</p>`; return; }
      const rows = ms.map((m) => [m, data.pcs[m.name]]);
      const os = {};
      rows.forEach(([, d]) => { if (d) { const k = `${d.os} ${d.os_version}`; os[k] ||= { n: 0, ended: d.os_ended, end: d.os_end }; os[k].n++; } });
      const old = Object.values(os).filter((o) => o.ended).reduce((a, o) => a + o.n, 0);
      body.querySelector(".inf-os").innerHTML = (old ? `<span class="inf-chip">${t("infChipOld", { n: old })}</span>` : "") + `<b>${t("infOs")}</b> ` + Object.entries(os).sort((a, b) => b[1].n - a[1].n)
        .map(([k, o]) => `<span class="${o.ended ? "inf-end" : ""}">${esc(k)}: <b class="num">${o.n}</b>${o.ended ? ` (${t("infEnded", { d: endText(o.end) })})` : ` <small>${t("infUntil", { d: endText(o.end) })}</small>`}</span>`).join(" · ");
      const key = { name: (r) => r[0].id, model: (r) => r[1]?.model || "", os: (r) => r[1] ? r[1].os_build : "", boot: (r) => -(r[1]?.boot_at || 0),
        cpu: (r) => -(r[1]?.threads || 0), ram: (r) => -(r[1]?.ram_gb || 0), proc: (r) => -(r[1]?.processes || 0), net: (r) => r[1]?.net.ip || "" }[sort] || ((r) => r[0].id);
      rows.sort((a, b) => (key(a) > key(b) ? 1 : key(a) < key(b) ? -1 : a[0].id - b[0].id));
      const head = [["name", t("pc")], ["model", t("infModel")], ["os", t("infSystem")], ["boot", t("infBoot")], ["cpu", t("infCpu")], ["ram", "RAM"],
        ["proc", t("infProc")], ["disks", t("infDisks")], ["net", t("infNet")], ["agent", t("infAgent")]];
      body.querySelector(".inf-wrap").innerHTML = `<table class="tbl inf-t"><thead><tr>${head.map(([k, l]) => `<th ${k === "disks" ? "" : `data-k="${k}" title="${t("sortHint")}"`} class="${sort === k ? "asc" : ""}">${l}</th>`).join("")}</tr></thead><tbody>
        ${rows.map(([m, d]) => d ? `<tr data-pc="${m.name}"><td><b>${m.name}</b><small>${esc(roomName(m.room))}, ${m.seat}</small></td>
          <td>${esc(d.model)}<small>${t("hwSerial")}: ${esc(d.serial)} · ${d.year}</small><small>BIOS ${esc(d.bios.version)} · ${endText(d.bios.date)}</small></td>
          <td class="${d.os_ended ? "inf-end" : ""}">${esc(d.os)} ${d.os_version}<small>${t("infBuild", { b: d.os_build })}${d.os_ended ? ` · ${t("infEnded", { d: endText(d.os_end) })}` : ""}</small></td>
          <td>${d.boot_at ? `${new Date(d.boot_at * 1000).toLocaleString(lang(), { day: "numeric", month: "numeric", hour: "2-digit", minute: "2-digit" })}<small>${t("infUp", { d: Math.floor(d.uptime_h / 24), h: d.uptime_h % 24 })}</small>` : `<span class="mini">${t("stOff")}</span>`}</td>
          <td>${esc(d.cpu)}<small>${t("infCores", { c: d.cores, t: d.threads })} · ${esc(d.gpu)}</small></td>
          <td class="num">${d.ram_gb} GB</td>
          <td>${d.processes != null ? `<b class="num">${d.processes}</b>` : "·"}<small>${t("infPrograms", { n: d.programs })}</small></td>
          <td>${d.disks.map((k) => `<span class="inf-d">${k.letter} ${esc(k.model)}<small>${esc(k.serial)}</small></span>`).join("")}</td>
          <td>${d.net.ip}<small>${d.net.mac} · ${t("net_" + d.net.kind)} ${d.net.speed_mbps >= 1000 ? d.net.speed_mbps / 1000 + " Gb/s" : d.net.speed_mbps + " Mb/s"}${d.net.speed_mbps === 100 ? ` · <b class="inf-slow">${t("infSlow")}</b>` : ""}</small></td>
          <td class="${d.agent !== data.agent_latest ? "inf-end" : ""}">${esc(d.agent)}${d.agent !== data.agent_latest ? `<small>${t("infAgentOld", { v: data.agent_latest })}</small>` : ""}</td></tr>`
          : `<tr data-pc="${m.name}" class="inf-none"><td><b>${m.name}</b><small>${esc(roomName(m.room))}, ${m.seat}</small></td><td colspan="9" class="mini">${t("pfNoData")}</td></tr>`).join("")}</tbody></table>`;
    };
    return w;
  }
  return w;
}

// One PC on a card. Set to a PC (source pc:PC-07) it shows that one; set to a group it shows the PC
// that needs attention most (worst state, then most problems), and says so.
const SEV = { crit: 3, warn: 2, ok: 1, grey: 0 };
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
// "89 °C" alone does not say what it is: name the kind when the short text starts with the number
const probLine = (i, m) => { const s = shortText(i, m); return /^[\d<>~]/.test(s) ? `${t("cat_" + i.category)}: ${s}` : s; };
function cardItem(item, def, env, el, body, sub, w) {
  const cfg = item.cfg || {};
  const redraw = () => w.update(store.fleet, true);
  w.update = (f) => {
    if (!f) return;
    const ms = machinesFor(item, def, f, env.vars() || {}).filter((m) => m.paired && !m.outside_plan);
    const one = (cfg.source || "").startsWith("pc:");
    const m = [...ms].sort((a, b) => (SEV[b.state] ?? 0) - (SEV[a.state] ?? 0) || b.issues.length - a.issues.length || a.id - b.id)[0];
    sub.textContent = m ? (one ? roomName(m.room) : t("pcCardWorst", { n: ms.length })) : "";
    if (!m) { body.innerHTML = `<p class="empty">${esc(cfg.empty || t("pfNoData"))}</p>`; setHonest(el, ""); return; }
    const d = hardwareFor([m.name], redraw)?.pcs[m.name], on = m.online !== false;
    setHonest(el, honestLine([m], cfg, "count") + (d ? " " + simBadge("inventory", { compact: true }) : ""));
    const row = (k, v, cls = "") => `<div class="pcc-r"><span>${k}</span><b class="num ${cls}">${v}</b></div>`;
    body.innerHTML = `<div class="pcc"><a class="pcc-h" href="#/pc?name=${encodeURIComponent(m.name)}"><b>${m.name}</b><span class="pillst ${m.state}">${stateLabel(m.state, m)}</span></a>
      <p class="mini">${esc(m.model)}${d ? ` · ${t("hwSerial")} ${esc(d.serial)}` : ""} · ${esc(roomName(m.room))}, ${m.seat}</p>
      ${on ? row("CPU", `${m.cpu}%`) + row("RAM", `${m.ram}%`) + row(t("hwSec_temp"), `${m.cpu_temp} °C`, m.categories.temp === "ok" ? "" : "inf-end")
        + `<p class="mini pcc-n">${t("hwNormal", { v: m.cpu_temp_normal })}</p>` + row(t("pcCardDisk"), `${m.disk}%`) + row(t("pcCardUp"), `${m.uptime_h} h`) : `<p class="mini">${t("stOff")}</p>`}
      ${d ? row("Windows", esc(d.os_version), d.os_ended ? "inf-end" : "") : ""}
      ${on && d ? d.fans.filter((x) => x.stopped).map((x) => row(cap(t("hwFan_" + x.name)), t("hwFanStop"), "hn-crit")).join("") : ""}
      ${m.issues.length ? `<ul class="pcc-i">${m.issues.slice(0, 3).map((i) => `<li class="${i.state}" title="${esc(reasonText(i, m))}">${esc(probLine(i, m))}</li>`).join("")}</ul>` : `<p class="mini">${t("pcCardNoProb")}</p>`}</div>`;
  };
  return w;
}

// one row per disk, the ones that need you first: SMART warnings, then wear, then the hottest
function disksItem(item, def, env, el, body, sub, w) {
  const cfg = item.cfg || {};
  const redraw = () => w.update(store.fleet, true);
  body.innerHTML = `<div class="inf"><div class="inf-wrap"></div></div>`;
  body.addEventListener("click", (e) => { const tr = e.target.closest("tr[data-pc]"); if (tr) location.hash = `#/pc?name=${encodeURIComponent(tr.dataset.pc)}`; });
  w.update = (f) => {
    if (!f) return;
    const ms = machinesFor(item, def, f, env.vars() || {});
    sub.textContent = t("inGroup", { n: ms.length });
    const data = hardwareFor(ms.map((m) => m.name), redraw);
    setHonest(el, honestLine(ms, cfg, "count") + " · " + t("dkHonest") + (data?.simulated ? " " + simBadge("smart", { compact: true }) : ""));
    if (!data) { body.querySelector(".inf-wrap").innerHTML = `<p class="empty">${t("wLoading")}</p>`; return; }
    const rows = ms.flatMap((m) => (data.pcs[m.name]?.disks || []).map((k) => ({ m, k })));
    const rank = (x) => (x.k.smart !== "ok" ? 0 : 1) * 1e6 - (x.k.wear ?? 0) * 1e3 - (x.k.temp ?? 0);
    rows.sort((a, b) => rank(a) - rank(b) || a.m.id - b.m.id);
    body.querySelector(".inf-wrap").innerHTML = rows.length ? `<table class="tbl inf-t dk-t"><thead><tr><th>${t("pc")}</th><th>${t("dkDisk")}</th><th>${t("infModel")}</th><th>${t("dkUsed")}</th>
      <th>${t("dkTemp")}</th><th>${t("dkHours")}</th><th>${t("dkWear")}</th><th>SMART</th></tr></thead><tbody>
      ${rows.map(({ m, k }) => `<tr data-pc="${m.name}"><td><b>${m.name}</b><small>${esc(roomName(m.room))}</small></td><td>${k.letter} ${k.bus.toUpperCase()}<small>${k.size_gb >= 1000 ? k.size_gb / 1000 + " TB" : k.size_gb + " GB"}</small></td>
        <td>${esc(k.model)}<small>${esc(k.serial)}</small></td><td class="num">${k.used != null ? k.used + "%" : "·"}</td><td class="num">${k.temp != null ? k.temp + " °C" : "·"}</td>
        <td class="num">${num(k.hours, 0)} h</td><td class="num">${k.wear != null ? k.wear + "%" : `<span class="mini">${t("dkNoWear")}</span>`}</td>
        <td class="${k.smart !== "ok" ? "inf-end" : ""}">${k.smart === "ok" ? t("dkSmartOk") : t("hwRealloc", { n: k.reallocated })}</td></tr>`).join("")}</tbody></table>`
      : `<p class="empty">${t("pfNoData")}</p>`;
  };
  return w;
}

function endText(ym) {
  const [y, m] = ym.split("-");
  return `${m}.${y}`;
}
