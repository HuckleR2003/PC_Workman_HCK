// Move / Przesuń on the built-in pages (Overview, the PC page, DeepMonitor, Reports).
//
// A page puts its cards in one 12-column grid, each with data-sx="<id>", and calls mountSections with the
// default width of each. Every card then gets a small bar (Details, Move, and Enlarge where it has one).
// Move lights up the corners of every card: drag a card anywhere and the others make room as you go
// (dropped on the middle of another card, the two swap); the dots on its four sides change its width or
// height, and a click on a dot folds or unfolds that side. Esc cancels, Done saves, Ctrl+Z undoes.
// What someone changed is kept on the server per person and page; "Reset to default" forgets it.
import { t } from "./i18n.js";
import { api, onFleet } from "./store.js";
import { toast } from "./shell.js";
import { closeFocus, openFocus } from "./focus.js";
import { addCtx } from "./ctxmenu.js";

export const UNIT = 40;                 // a height step, in pixels
const COLS = 12, GAP = 14;

export const SXI = {
  grip: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M8 11V5.5a1.5 1.5 0 013 0V10M11 10V4.5a1.5 1.5 0 013 0V10M14 10V5.5a1.5 1.5 0 013 0v7.5a7 7 0 01-7 7h-.6a6 6 0 01-4.6-2.2L3.5 15a1.6 1.6 0 012.4-2.1L8 15V11"/></svg>',
  info: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/></svg>',
  expand: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>',
};

// The bar on every card and widget: Details, Move, and Enlarge where there is one.
export function barHtml(name, expand) {
  const n = name.replace(/"/g, "&quot;");
  return `<div class="sx-bar" role="toolbar" aria-label="${t("sxBar")}: ${n}">
    <button type="button" class="sx-b" data-sxb="details" aria-label="${t("sxDetails")}: ${n}">${SXI.info}<span>${t("sxDetails")}</span></button>
    <button type="button" class="sx-b sx-mv" data-sxb="move" aria-label="${t("sxMove")}: ${n}">${SXI.grip}<span>${t("sxMove")}</span></button>
    ${expand ? `<button type="button" class="sx-b sx-x" data-sxb="expand" title="${t("fcOpen")}" aria-label="${t("fcOpen")}: ${n}">${SXI.expand}</button>` : ""}</div>`;
}

// Lit corners and the four dots, shown while arranging.
export function frameHtml(name) {
  return `<div class="sx-ui" aria-hidden="true"><i class="sx-k k-tl"></i><i class="sx-k k-tr"></i><i class="sx-k k-bl"></i><i class="sx-k k-br"></i>
    <span class="sx-tag"><b>${name}</b><span class="sx-size"></span></span>
    ${["n", "e", "s", "w"].map((s) => `<button type="button" tabindex="-1" class="sx-dot sx-dot-${s}" data-side="${s}" title="${t("sxDot_" + s)}"><i></i></button>`).join("")}</div>`;
}

let cache = null;
async function layouts(force) {
  if (!cache || force) { const r = await api("/api/page_layouts"); if (r.ok) cache = r.data; }
  return cache;
}

const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

// The Details window. info: { text, how, rows: [[label, html]], table: {head: [...], rows: [[html...]]}, links: [[label, href]] }
export function detailsHtml(info, where) {
  return `<div class="sxd">
    ${info.text ? `<p class="sxd-what">${info.text}</p>` : ""}
    ${info.rows?.length ? `<dl class="sxd-kv">${info.rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("")}</dl>` : ""}
    ${info.table?.rows?.length ? `<div class="sxd-tw"><table class="tbl sxd-tbl"><thead><tr>${info.table.head.map((h) => `<th>${h}</th>`).join("")}</tr></thead>
      <tbody>${info.table.rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
      ${info.table.more ? `<p class="mini">${info.table.more}</p>` : ""}` : info.table ? `<p class="mini">${info.table.empty || t("sxdNone")}</p>` : ""}
    ${info.how ? `<p class="mini sxd-how"><b>${t("sxdHow")}</b> ${info.how}</p>` : ""}
    ${where ? `<p class="mini sxd-lay">${where}</p>` : ""}
    <div class="sxd-links">${(info.links || []).map(([l, h]) => `<a class="btn sm" href="${h}">${l} →</a>`).join("")}
      <button type="button" class="btn sm" data-sxd="move">${SXI.grip} ${t("sxMove")}</button></div></div>`;
}

export function sizeText(w, h, c) {
  return c ? t("sxFolded") : t("sxSize", { w, h: h ? `${h * UNIT} px` : t("sxAuto") });
}

// defs: [{ id, w, rs, minW, title(), details(), expand() }]   opts: { pageTitle }
export function mountSections(grid, page, defs, opts = {}) {
  const byId = new Map(defs.map((d) => [d.id, d]));
  const els = new Map();
  for (const d of defs) { const el = grid.querySelector(`[data-sx="${d.id}"]`); if (el) els.set(d.id, el); }
  const defaults = () => defs.filter((d) => els.has(d.id)).map((d) => ({ id: d.id, w: d.w, h: null, c: false }));
  const copy = (xs) => xs.map((x) => ({ ...x }));
  let items = defaults(), saved = JSON.stringify(items), base = saved, on = false, undo = [], redo = [], held = null, bar = null, gone = false;
  const prevW = new Map();
  grid.classList.add("sx");
  const live = document.createElement("p");
  live.className = "sr"; live.setAttribute("aria-live", "polite");
  grid.after(live);
  const say = (s) => { live.textContent = s; };
  const nameOf = (id) => byId.get(id).title();

  // ---- drawing
  let lastShape = "", resizeT = 0;
  function apply() {
    const want = items.map((x) => x.id), have = [...grid.children].filter((c) => c.dataset.sx).map((c) => c.dataset.sx);
    if (want.join() !== have.join()) for (const id of want) grid.appendChild(els.get(id));
    items.forEach((it, i) => {
      const el = els.get(it.id), d = byId.get(it.id);
      el.style.gridColumn = `span ${it.w}`;
      // a tall card (the honeycomb) spans only as many rows as there are cards next to it, so no empty rows are left under it
      let rs = 0;
      if (d.rs && !it.h && !it.c) {
        const room = 12 - it.w;
        for (const nx of items.slice(i + 1)) { if (rs >= d.rs || nx.w > room) break; rs++; }
      }
      el.style.gridRow = rs > 1 ? `span ${rs}` : "";
      // nothing below its group: it can stay in view while the cards next to it scroll (it never covers a card)
      el.classList.toggle("sx-stick", rs > 1 && i + rs + 1 === items.length);
      el.style.height = !it.c && it.h ? `${it.h * UNIT}px` : "";
      el.classList.toggle("sx-fixed", !!it.h && !it.c);
      el.classList.toggle("sx-c", !!it.c);
      el.querySelector(":scope > .sx-ui .sx-size")?.replaceChildren(sizeText(it.w, it.h, it.c));
      let fold = el.querySelector(":scope > .sx-open");
      if (it.c && !fold) {
        el.insertAdjacentHTML("afterbegin", `<button type="button" class="sx-open" aria-expanded="false"><b>${esc(d.title())}</b><span>${t("sxUnfold")}</span></button>`);
        fold = el.querySelector(":scope > .sx-open");
        fold.onclick = () => { if (on) return; const was = copy(items); items = items.map((x) => (x.id === it.id ? { ...x, c: false } : x)); apply(); persist(was); };
      } else if (!it.c && fold) fold.remove();
    });
    // charts that size themselves on window resize (the PC history chart) redraw at the new width
    const shape = items.map((x) => `${x.id}${x.w}${x.h}${x.c}`).join();
    if (shape !== lastShape) { lastShape = shape; clearTimeout(resizeT); resizeT = setTimeout(() => window.dispatchEvent(new Event("resize")), 120); }
  }

  // ---- the bar on each card
  for (const [id, el] of els) {
    el.insertAdjacentHTML("afterbegin", barHtml(byId.get(id).title(), !!byId.get(id).expand));
    el.querySelector(":scope > .sx-bar").addEventListener("click", (e) => {
      const b = e.target.closest("[data-sxb]");
      if (!b) return;
      e.stopPropagation();
      if (b.dataset.sxb === "details") details(id);
      else if (b.dataset.sxb === "move") start(id);
      else byId.get(id).expand?.();
    });
  }
  apply();
  layouts().then((d) => {
    if (gone || on) return;
    const s = d?.layouts?.[page];
    if (s) { items = merge(s.items); saved = JSON.stringify(items); apply(); }
    // links that open straight into Move (…&arrange=1) or a card's Details (…&details=needs)
    const q = new URLSearchParams(location.hash.split("?")[1] || "");
    if (q.get("details") && els.has(q.get("details"))) details(q.get("details"));
    else if (q.get("arrange") === "1") start(q.get("focus") && els.has(q.get("focus")) ? q.get("focus") : undefined);
  });
  function merge(list) {
    const known = list.filter((x) => els.has(x.id)).map((x) => ({ id: x.id, w: Math.max(byId.get(x.id).minW || 2, x.w), h: x.h ?? null, c: !!x.c }));
    return [...known, ...defaults().filter((x) => !known.some((k) => k.id === x.id))];
  }

  // ---- Details
  function where(id) {
    const i = items.findIndex((x) => x.id === id), it = items[i];
    return t("sxWhere", { i: i + 1, n: items.length, size: sizeText(it.w, it.h, it.c) });
  }
  function details(id) {
    const d = byId.get(id);
    openFocus({
      title: d.title(), sub: t("sxdSub", { page: opts.pageTitle || "" }), wide: true,
      mount(body) {
        const draw = () => {
          body.innerHTML = detailsHtml(d.details?.() || {}, where(id));
          body.querySelector("[data-sxd=move]").onclick = () => { closeFocus(); setTimeout(() => start(id), 60); };
        };
        draw();
        const off = onFleet(() => { if (!body.contains(document.activeElement) || document.activeElement === body) draw(); });
        return off;
      },
    });
  }

  // ---- arranging
  function start(focusId) {
    if (on) { if (focusId) els.get(focusId)?.focus(); return; }
    on = true; undo = []; redo = []; held = null; base = JSON.stringify(items);
    grid.classList.add("sx-on");
    grid.querySelectorAll(".tip").forEach((x) => (x.style.display = "none"));   // a hover card left open under the frame
    grid.dataset.end = t("sxEnd");
    for (const [id, el] of els) {
      el.insertAdjacentHTML("beforeend", frameHtml(esc(nameOf(id))));
      el.tabIndex = 0;
      el.setAttribute("role", "group");
      el.setAttribute("aria-roledescription", t("sxSection"));
      label(el, id);
    }
    apply();
    const row = document.getElementById("actRow");
    bar = row ? { nodes: [...row.childNodes], hidden: row.hidden } : null;
    drawBar();
    grid.addEventListener("pointerdown", down);
    document.addEventListener("keydown", keys, true);
    window.addEventListener("beforeunload", guard);
    say(t("sxOnSay"));
    if (focusId) {
      const el = els.get(focusId);
      el.classList.add("sx-hi");
      setTimeout(() => el.classList.remove("sx-hi"), 1200);
      el.focus({ preventScroll: true });
      el.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
  }
  function label(el, id) {
    const it = items.find((x) => x.id === id);
    el.setAttribute("aria-label", `${nameOf(id)}. ${sizeText(it.w, it.h, it.c)}. ${t("sxKeys")}`);
  }
  function stop() {
    if (!on) return;
    on = false; held = null;
    grid.classList.remove("sx-on");
    grid.querySelectorAll(".tip").forEach((x) => (x.style.display = "none"));
    for (const [, el] of els) {
      el.querySelector(":scope > .sx-ui")?.remove();
      el.classList.remove("sx-held", "sx-drag", "sx-rs");
      ["tabindex", "role", "aria-roledescription", "aria-label"].forEach((a) => el.removeAttribute(a));
    }
    grid.removeEventListener("pointerdown", down);
    document.removeEventListener("keydown", keys, true);
    window.removeEventListener("beforeunload", guard);
    const row = document.getElementById("actRow");
    if (row && bar) { row.replaceChildren(...bar.nodes); row.hidden = bar.hidden; }
    bar = null;
  }
  const dirty = () => JSON.stringify(items) !== base;
  const guard = (e) => { if (on && dirty()) { e.preventDefault(); e.returnValue = ""; } };
  function commit(was, why) {
    if (JSON.stringify(was) === JSON.stringify(items)) return;
    undo.push(was); if (undo.length > 100) undo.shift();
    redo = [];
    for (const [id, el] of els) label(el, id);
    drawBar();
    if (why) say(why);
  }
  function back() {
    if (!undo.length) { say(t("glNothingUndo")); return; }
    redo.push(copy(items)); items = undo.pop(); flip(apply); drawBar(); say(t("glUndone"));
  }
  function forward() {
    if (!redo.length) { say(t("glNothingRedo")); return; }
    undo.push(copy(items)); items = redo.pop(); flip(apply); drawBar(); say(t("glRedone"));
  }
  function drawBar() {
    const row = document.getElementById("actRow");
    if (!row || !on) return;
    const isDefault = JSON.stringify(items) === JSON.stringify(defaults());
    row.hidden = false;
    row.innerHTML = `<div class="act-l"><span class="own-chip gl-chip sx-chip">${SXI.grip} ${t("sxOnChip")}</span><span class="mini gl-hint">${t("sxHint")}</span>${dirty() ? `<span class="gl-dirty">${t("glUnsaved")}</span>` : ""}</div>
      <div class="act-bar" role="toolbar" aria-label="${t("actBar")}">
        <button class="btn sm" id="sxUndo" title="Ctrl+Z" ${undo.length ? "" : "disabled"}>${t("glUndo")}</button>
        <button class="btn sm" id="sxRedo" title="Ctrl+Y" ${redo.length ? "" : "disabled"}>${t("glRedo")}</button>
        <button class="btn sm" id="sxReset" ${isDefault ? "disabled" : ""} title="${t("sxResetTitle")}">${t("sxReset")}</button>
        <button class="btn sm ghost" id="sxCancel" title="Esc">${t("sxCancel")}</button>
        <button class="btn sm primary" id="sxDone">${t("sxDone")}</button></div>`;
    row.querySelector("#sxUndo").onclick = back;
    row.querySelector("#sxRedo").onclick = forward;
    row.querySelector("#sxReset").onclick = reset;
    row.querySelector("#sxCancel").onclick = cancel;
    row.querySelector("#sxDone").onclick = done;
  }
  function reset() {
    const was = copy(items);
    items = defaults(); prevW.clear();
    flip(apply); commit(was, t("sxResetSay"));
  }
  function cancel() {
    const changed = dirty();
    items = JSON.parse(base);
    flip(apply); stop();
    if (changed) toast(t("sxCancelled"));
  }
  async function persist(was) {
    const now = JSON.stringify(items);
    if (now === saved) return true;
    const isDefault = now === JSON.stringify(defaults());
    const r = await api("/api/page_layouts/save", isDefault ? { page, reset: true } : { page, layout: { v: 1, items } });
    if (!r.ok) {
      toast(t(r.data?.error === "viewer_read_only" ? "cxViewer" : "sxErr"));
      if (was) { items = was; apply(); }
      return false;
    }
    cache = { layouts: r.data.layouts, pages: r.data.pages };
    saved = now;
    return true;
  }
  async function done() {
    const changed = JSON.stringify(items) !== saved;
    if (changed && !(await persist())) return;
    stop();
    if (changed) toast(t(JSON.stringify(items) === JSON.stringify(defaults()) ? "sxResetDone" : "sxSaved"));
  }

  // Smooth moves: every card slides from where it was to where it lands.
  function flip(change) {
    const before = new Map([...els].map(([id, el]) => [id, el.getBoundingClientRect()]));
    change();
    for (const [id, el] of els) {
      if (el.classList.contains("sx-drag")) continue;
      const a = before.get(id), b = el.getBoundingClientRect(), dx = a.left - b.left, dy = a.top - b.top;
      if (!dx && !dy) continue;
      el.style.transition = "none";
      el.style.transform = `translate(${dx}px, ${dy}px)`;
      requestAnimationFrame(() => requestAnimationFrame(() => {
        el.style.transition = "transform .26s cubic-bezier(.2,.8,.2,1)";
        el.style.transform = "";
        setTimeout(() => { el.style.transition = ""; }, 300);
      }));
    }
  }

  // ---- mouse and touch
  function hit(x, y, self) {
    for (const el of document.elementsFromPoint(x, y)) {
      const s = el.closest?.("[data-sx]");
      if (s && s !== self && grid.contains(s)) return s;
    }
    return null;
  }
  function orderFor(order0, id, target, x, y) {
    const tid = target.dataset.sx, r = target.getBoundingClientRect();
    const px = (x - r.left) / r.width, py = (y - r.top) / r.height;
    const rest = order0.filter((k) => k !== id);
    if (px > 0.3 && px < 0.7 && py > 0.3 && py < 0.7) {          // the middle: the two swap
      const out = [...order0], a = out.indexOf(id), b = out.indexOf(tid);
      [out[a], out[b]] = [out[b], out[a]];
      return { order: out, swap: tid };
    }
    const before = py < 0.3 || (py <= 0.7 && px < 0.5);
    const i = rest.indexOf(tid) + (before ? 0 : 1);
    return { order: [...rest.slice(0, i), id, ...rest.slice(i)], swap: null };
  }
  function down(e) {
    if (!on || e.button !== 0 || !e.target.closest(".sx-ui")) return;
    const el = e.target.closest("[data-sx]");
    if (!el) return;
    e.preventDefault();
    el.focus({ preventScroll: true });
    const id = el.dataset.sx, was = copy(items), sx = e.clientX, sy = e.clientY, dot = e.target.closest(".sx-dot");
    let moved = false;
    const finish = (fn) => {
      const up = (ev) => { document.removeEventListener("pointermove", fn); document.removeEventListener("pointerup", up); document.removeEventListener("pointercancel", up); end(ev); };
      document.addEventListener("pointermove", fn);
      document.addEventListener("pointerup", up);
      document.addEventListener("pointercancel", up);
    };
    let end;
    if (dot) {
      const side = dot.dataset.side, it0 = items.find((x) => x.id === id), d = byId.get(id);
      const gr = grid.getBoundingClientRect(), colW = (gr.width + GAP) / COLS;
      const h0 = it0.h || Math.max(2, Math.round(el.getBoundingClientRect().height / UNIT));
      const minW = d.minW || 3;
      finish((ev) => {
        const dx = ev.clientX - sx, dy = ev.clientY - sy;
        if (!moved && Math.hypot(dx, dy) < 4) return;
        if (!moved) { moved = true; el.classList.add("sx-rs"); }
        const n = { ...it0 };
        if (side === "e") n.w = Math.max(minW, Math.min(COLS, it0.w + Math.round(dx / colW)));
        if (side === "w") n.w = Math.max(minW, Math.min(COLS, it0.w - Math.round(dx / colW)));
        if (side === "s") { n.h = Math.max(2, Math.min(40, h0 + Math.round(dy / UNIT))); n.c = false; }
        if (side === "n") { n.h = Math.max(2, Math.min(40, h0 - Math.round(dy / UNIT))); n.c = false; }
        const cur = items.find((x) => x.id === id);
        if (n.w !== cur.w || n.h !== cur.h || n.c !== cur.c) { items = items.map((x) => (x.id === id ? n : x)); flip(apply); }
      });
      end = () => {
        el.classList.remove("sx-rs");
        if (!moved) return toggleSide(id, side);
        const it = items.find((x) => x.id === id);
        commit(was, t("sxSizedSay", { name: nameOf(id), size: sizeText(it.w, it.h, it.c) }));
      };
      return;
    }
    const order0 = items.map((x) => x.id);
    let ghost = null, cur = order0.join(), mark = null, last = null, raf = 0;
    // held near the top or bottom edge: the page keeps scrolling, and the cards keep making room
    const sc = grid.closest(".content") || document.scrollingElement;
    const tick = () => {
      raf = 0;
      if (!last || !moved) return;
      const y = last.clientY, lo = innerHeight - 80, hi = 120;
      const d = y > lo ? Math.min(26, 6 + (y - lo) / 3) : y < hi ? -Math.min(26, 6 + (hi - y) / 3) : 0;
      if (!d) return;
      const before = sc.scrollTop;
      sc.scrollBy(0, d);
      if (sc.scrollTop !== before) place(last);
      raf = requestAnimationFrame(tick);
    };
    const place = (ev) => {
      if (!moved) {
        moved = true;
        el.classList.add("sx-drag");
        document.body.classList.add("sx-dragging");
        ghost = document.createElement("div");
        ghost.className = "sx-ghost";
        const r = el.getBoundingClientRect();
        ghost.style.width = Math.min(r.width, 360) + "px";
        ghost.innerHTML = `${SXI.grip}<b>${esc(nameOf(id))}</b><span>${sizeText(items.find((x) => x.id === id).w, items.find((x) => x.id === id).h, items.find((x) => x.id === id).c)}</span>`;
        document.body.appendChild(ghost);
      }
      ghost.style.transform = `translate(${ev.clientX + 16}px, ${ev.clientY + 12}px)`;
      const target = hit(ev.clientX, ev.clientY, el);
      let next = null, swap = null;
      if (target) ({ order: next, swap } = orderFor(order0, id, target, ev.clientX, ev.clientY));
      else {
        const others = [...els.values()].filter((x) => x !== el).map((x) => x.getBoundingClientRect());
        const rest = order0.filter((k) => k !== id);
        if (others.length && ev.clientY > Math.max(...others.map((r) => r.bottom))) next = [...rest, id];
        else if (others.length && ev.clientY < Math.min(...others.map((r) => r.top))) next = [id, ...rest];
      }
      if (mark !== (swap || null)) {
        grid.querySelector(".sx-swap")?.classList.remove("sx-swap");
        if (swap) els.get(swap).classList.add("sx-swap");
        mark = swap || null;
      }
      if (next && next.join() !== cur) {
        cur = next.join();
        flip(() => { items = next.map((k) => items.find((x) => x.id === k)); apply(); });
      }
    };
    finish((ev) => {
      if (!moved && Math.hypot(ev.clientX - sx, ev.clientY - sy) < 5) return;
      last = { clientX: ev.clientX, clientY: ev.clientY };
      place(ev);
      if (!raf) raf = requestAnimationFrame(tick);
    });
    end = (ev) => {
      last = null; cancelAnimationFrame(raf); raf = 0;
      el.classList.remove("sx-drag");
      document.body.classList.remove("sx-dragging");
      grid.querySelector(".sx-swap")?.classList.remove("sx-swap");
      ghost?.remove();
      if (!moved) return;
      if (ev?.type === "pointercancel") { items = was; flip(apply); return; }
      const i = items.findIndex((x) => x.id === id);
      commit(was, t("sxMovedSay", { name: nameOf(id), i: i + 1, n: items.length }));
    };
    dragCancel = () => { last = null; items = was; flip(apply); el.classList.remove("sx-drag"); document.body.classList.remove("sx-dragging"); ghost?.remove(); grid.querySelector(".sx-swap")?.classList.remove("sx-swap"); moved = false; };
  }
  let dragCancel = null;
  // A click on a dot: top or bottom folds the card to its title (and back), left or right makes it full width (and back).
  function toggleSide(id, side) {
    const was = copy(items), d = byId.get(id);
    items = items.map((x) => {
      if (x.id !== id) return x;
      if (side === "n" || side === "s") return { ...x, c: !x.c };
      if (x.w < COLS) { prevW.set(id, x.w); return { ...x, w: COLS }; }
      return { ...x, w: prevW.get(id) || (d.w < COLS ? d.w : 6) };
    });
    flip(apply);
    const it = items.find((x) => x.id === id);
    commit(was, t("sxSizedSay", { name: nameOf(id), size: sizeText(it.w, it.h, it.c) }));
  }

  // ---- keyboard: Enter picks a card up, arrows move it, Shift+arrows resize, F folds, Enter drops, Esc puts it back
  function keys(e) {
    if (!on || e.target.closest?.("input, textarea, select, .focus-veil, .ctx")) return;
    const k = e.key.toLowerCase();
    if ((e.ctrlKey || e.metaKey) && k === "z" && !e.shiftKey) { e.preventDefault(); return back(); }
    if ((e.ctrlKey || e.metaKey) && (k === "y" || (k === "z" && e.shiftKey))) { e.preventDefault(); return forward(); }
    const el = e.target.closest?.("[data-sx]");
    if (e.key === "Escape") {
      e.preventDefault(); e.stopPropagation();
      if (document.body.classList.contains("sx-dragging") && dragCancel) { dragCancel(); say(t("gl_cancelled", { name: "" })); return; }
      if (held) { items = held.was; flip(apply); els.get(held.id).classList.remove("sx-held"); say(t("sxPutBack", { name: nameOf(held.id) })); held = null; drawBar(); return; }
      return cancel();
    }
    if (!el || e.target !== el || !grid.contains(el)) return;
    const id = el.dataset.sx;
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      if (!held) { held = { id, was: copy(items) }; el.classList.add("sx-held"); say(t("sxGrabbed", { name: nameOf(id) })); }
      else { const was = held.was; held = null; el.classList.remove("sx-held"); const i = items.findIndex((x) => x.id === id); commit(was, t("sxMovedSay", { name: nameOf(id), i: i + 1, n: items.length })); }
      return;
    }
    if (!held || held.id !== id) return;
    const dir = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[e.key];
    if (k === "f") { e.preventDefault(); items = items.map((x) => (x.id === id ? { ...x, c: !x.c } : x)); flip(apply); }
    else if (dir && e.shiftKey) {
      e.preventDefault();
      const d = byId.get(id), r = el.getBoundingClientRect();
      items = items.map((x) => {
        if (x.id !== id) return x;
        if (e.key === "ArrowLeft" || e.key === "ArrowRight") return { ...x, w: Math.max(d.minW || 3, Math.min(COLS, x.w + dir)) };
        const h = x.h || Math.max(2, Math.round(r.height / UNIT));
        return { ...x, h: Math.max(2, Math.min(40, h + dir)), c: false };
      });
      flip(apply);
    } else if (dir) {
      e.preventDefault();
      const i = items.findIndex((x) => x.id === id), j = Math.max(0, Math.min(items.length - 1, i + dir));
      if (i === j) return;
      const out = [...items]; out.splice(j, 0, out.splice(i, 1)[0]);
      flip(() => { items = out; apply(); });
      el.scrollIntoView({ block: "nearest" });
    } else return;
    const it = items.find((x) => x.id === id), i = items.findIndex((x) => x.id === id);
    say(`${nameOf(id)}: ${t("sxPos", { i: i + 1, n: items.length })}, ${sizeText(it.w, it.h, it.c)}`);
    el.focus({ preventScroll: true });
  }

  // ---- the right-click menu
  const offCtx = addCtx({
    find(target) {
      if (!grid.isConnected) return null;
      const el = target.closest?.("[data-sx]");
      const pageActs = [
        { label: t(on ? "sxDone" : "sxMovePage"), icon: SXI.grip, run: () => (on ? done() : start()) },
        { label: t("sxReset"), run: () => { if (!on) start(); reset(); }, disabled: JSON.stringify(items) === JSON.stringify(defaults()) },
      ];
      if (!el || !grid.contains(el)) return { page: pageActs };
      const id = el.dataset.sx, d = byId.get(id);
      const acts = [
        { label: t("sxDetails"), icon: SXI.info, run: () => details(id) },
        { label: t("sxMove"), icon: SXI.grip, run: () => start(id) },
        ...(d.expand ? [{ label: t("fcOpen"), icon: SXI.expand, run: () => d.expand() }] : []),
        { label: t(items.find((x) => x.id === id).c ? "sxUnfold" : "sxFold"), run: () => { const was = copy(items); items = items.map((x) => (x.id === id ? { ...x, c: !x.c } : x)); apply(); if (on) commit(was); else persist(was); } },
        ...(opts.duplicate ? [{ label: t("cxDupPage"), run: opts.duplicate }] : []),
        { label: t("cxAsk"), run: () => { location.hash = `#/support?cat=general&subject=${encodeURIComponent(t("cxAskSubject", { what: d.title(), page: opts.pageTitle || "" }))}`; } },
      ];
      return { title: esc(d.title()), actions: acts, page: pageActs };
    },
  });

  return {
    start, stop, details,
    arranging: () => on,
    items: () => copy(items),
    destroy() {
      gone = true;
      clearTimeout(resizeT);
      if (on) stop();
      offCtx();
      live.remove();
    },
  };
}
