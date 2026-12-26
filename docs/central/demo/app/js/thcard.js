// Thresholds that inherit (fleet > room > PC), the same card on a PC's page and a room's page.
// Each value says where it comes from, shows the whole chain, and can be changed at this level or
// put back to the level above.
import { roomName, t } from "./i18n.js";
import { api } from "./store.js";
import { esc } from "./shell.js";

export async function drawThresholdCard(el, scope, target) {
  if (!el) return;
  const q = scope === "pcs" ? `pc=${encodeURIComponent(target)}` : `room=${encodeURIComponent(target)}`;
  const r = await api(`/api/thresholds?${q}`);
  if (!r.ok) { el.innerHTML = `<p class="pad mini">${t("pcUnknown")}</p>`; return; }
  const d = r.data, here = scope === "pcs" ? "pc" : "room";
  const src = (f) => f === "pc" ? t("thFromPc") : f === "room" ? t("thFromRoom", { room: esc(roomName(d.room)) }) : t("thFromFleet");
  const chain = (k, x) => {
    const lv = [["fleet", d.chain[k].fleet], ["room", d.chain[k].room], ...(scope === "pcs" ? [["pc", d.chain[k].pc]] : [])];
    return `<span class="th-chain" aria-label="${t("thWhere")}">${lv.map(([lvl, v]) => `<span class="th-lv ${x.from === lvl ? "th-win" : ""} ${v == null ? "none" : ""}">
      <small>${lvl === "fleet" ? t("thLvFleet") : lvl === "room" ? esc(roomName(d.room)) : esc(target)}</small><b>${v == null ? "·" : v}</b></span>`).join('<span class="th-arr">›</span>')}</span>`;
  };
  el.innerHTML = `<table class="tbl th-tbl"><thead><tr><th>${t("thRule")}</th><th class="num">${t("thVal")}</th><th>${t("thWhere")}</th><th></th></tr></thead><tbody>
    ${Object.entries(d.keys).map(([k, x]) => `<tr><td>${t("cf_alerts_" + k)}</td>
      <td class="num"><b>${x.value}</b> ${t("cu_alerts_" + k)}</td>
      <td>${chain(k, x)}<div class="mini"><span class="th-src ${x.from}">${src(x.from)}</span>${x.from !== "fleet" ? ` ${t("thUp", { v: x.up, from: src(x.up_from) })}` : ""}</div></td>
      <td class="th-act"><input type="number" data-k="${k}" value="${x.value}" aria-label="${t("thChange")}: ${t("cf_alerts_" + k)}">
        <button class="btn sm" data-set="${k}">${t(scope === "pcs" ? "thSetPc" : "thSetRoom")}</button>${x.from === here ? `<button class="btn sm" data-restore="${k}">${t("thRestore")}</button>` : ""}</td></tr>`).join("")}</tbody></table>
    ${scope === "rooms" && d.pc_exceptions ? `<p class="mini pad">${t("thRoomPcs", { n: d.pc_exceptions })}</p>` : ""}
    <p class="mini pad th-msg" id="thMsg-${scope}">${t(scope === "pcs" ? "thNote" : "thNoteRoom")} <a href="#/central?sec=alerts">${t("thAll")} →</a></p>`;
  const set = async (k, value) => {
    const res = await api("/api/thresholds/set", { scope, target, key: k, value });
    if (!res.ok) { el.querySelector(".th-msg").textContent = t("the_" + res.data.error); return; }
    drawThresholdCard(el, scope, target);
  };
  el.querySelectorAll("[data-set]").forEach((b) => (b.onclick = () => set(b.dataset.set, +el.querySelector(`input[data-k="${b.dataset.set}"]`).value)));
  el.querySelectorAll("[data-restore]").forEach((b) => (b.onclick = () => set(b.dataset.restore, null)));
}

// Programs running on a PC; the admin can close one that is not part of Windows, after confirming.
export async function drawProcesses(el, pc, onDone) {
  if (!el) return;
  const r = await api(`/api/processes?pc=${encodeURIComponent(pc)}`);
  if (!r.ok) { el.innerHTML = `<p class="pad mini">${t(r.data.error === "outside_plan" ? "outPlanWhy" : "pcUnknown")}</p>`; return; }
  const d = r.data;
  el.innerHTML = `${d.online ? "" : `<p class="pad mini">${t("procOffline")}</p>`}<table class="tbl pr-tbl"><thead><tr><th>${t("procName")}</th><th class="num">CPU</th><th class="num">RAM</th><th>${t("procUser")}</th><th></th></tr></thead><tbody>
    ${d.processes.map((p) => `<tr class="${p.why ? "hot" : ""} ${p.protected ? "sys" : ""}"><td><code>${esc(p.name)}</code>${p.why ? ` <span class="pillst warn">${t("procWhy")}</span>` : ""}</td>
      <td class="num">${p.cpu}%</td><td class="num">${p.ram_mb >= 1024 ? (p.ram_mb / 1024).toFixed(1) + " GB" : p.ram_mb + " MB"}</td><td class="mini">${p.user === "SYSTEM" ? "SYSTEM" : t("procStudent")}</td>
      <td>${p.protected ? `<span class="mini" title="${t("procSysWhy")}">🔒 ${t("procSys")}</span>` : d.can_close && d.online ? `<button class="btn sm" data-close="${p.pid}" data-name="${esc(p.name)}">${t("procClose")}</button>` : ""}</td></tr>`).join("")}</tbody></table>
    <div class="pr-confirm" id="prConfirm" hidden></div>
    <p class="mini pad" id="prMsg">${t("procNote")}</p>`;
  el.querySelectorAll("[data-close]").forEach((b) => (b.onclick = () => {
    const box = el.querySelector("#prConfirm");
    box.hidden = false;
    box.innerHTML = `<b>${t("procAskT", { name: esc(b.dataset.name), pc: esc(pc) })}</b><p class="mini">${t("procAsk", { pc: esc(pc) })}</p>
      <div class="pr-row"><input id="prType" autocomplete="off" placeholder="${esc(pc)}" aria-label="${t("procTypeL")}"><button class="btn sm danger" id="prYes">${t("procYes")}</button><button class="btn sm" id="prNo">${t("procNo")}</button></div>`;
    box.querySelector("#prType").focus();
    box.querySelector("#prNo").onclick = () => { box.hidden = true; };
    box.querySelector("#prYes").onclick = async () => {
      const res = await api("/api/processes/close", { pc, pid: Number(b.dataset.close), confirm: box.querySelector("#prType").value.trim() });
      if (!res.ok) { box.querySelector(".mini").textContent = t("procErr_" + res.data.error); return; }
      await drawProcesses(el, pc, onDone);
      el.querySelector("#prMsg").textContent = t("procDone", { name: res.data.closed.name });
      onDone?.();
    };
  }));
}
