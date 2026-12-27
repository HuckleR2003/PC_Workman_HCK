// A dashboard's widgets on the free grid: shown, filtered by the dashboard's variables, and arranged in place.
import { roomName, t } from "./i18n.js";
import { openFocus, closeFocus } from "./focus.js";
import { replaceQuiet } from "./nav.js";
import { api, onFleet, setDashboards, store } from "./store.js";
import { esc, setActions, toast } from "./shell.js";
import { COLS, GridEditor, bottom, copyItems, insert, place } from "./gridlayout.js";
import { METRIC, aggregate, autoTitle, fmt, machinesFor, makeItem, sourceText } from "./widgets.js";
import { barHtml, detailsHtml, frameHtml, SXI } from "./sections.js";
import { addCtx } from "./ctxmenu.js";
import { stateLabel } from "./i18n.js";
import { newId, openPicker } from "./picker.js";
import { groupOf } from "./views/dashboards.js";
import { help } from "./help.js";
import { packTabs } from "./dashtabs.js";

export const ROW = 64, GAP = 14;

const minOf = (type) => {
  const k = store.dashboards?.kit?.types[type];
  return k ? { w: k.min_w, h: k.min_h } : { w: 2, h: 1 };
};

// opts: { params, asCat, restoreActions() }
export function mountGrid(host, varsHost, def, opts) {
  const lay = def.layout || { v: 2, vars: { room: "", tag: "", range: "live" }, items: [] };
  let items = copyItems(lay.items), widgets = new Map(), editor = null, saved = JSON.stringify(items);
  const p = new URLSearchParams(location.hash.split("?")[1] || "");      // the address as it is now, not as the page opened
  const vars = { room: p.get("vroom") ?? lay.vars.room ?? "", tag: p.get("vtag") ?? lay.vars.tag ?? "", range: p.get("vrange") ?? lay.vars.range ?? "live" };
  const live = document.createElement("p");
  live.className = "sr"; live.setAttribute("aria-live", "polite"); live.id = "glLive";
  host.classList.add("gl");
  host.style.setProperty("--row", ROW + "px");
  host.after(live);

  // ---- drawing
  function position(el, it) {
    el.style.gridColumn = `${it.x + 1} / span ${it.w}`;
    el.style.gridRow = `${it.y + 1} / span ${it.h}`;
  }
  function build(it) {
    const w = makeItem(it, def, { vars: () => vars });
    w.sig = JSON.stringify([it.type, it.title, it.cfg]);
    position(w.el, it);
    w.el.classList.toggle("locked", !!it.locked);
    const exp = w.el.querySelector(".w-exp");
    if (exp) exp.onclick = () => focusItem(w.item || it);
    w.el.insertAdjacentHTML("afterbegin", barHtml(it.title || autoTitle(it, def), false));
    w.el.querySelector(":scope > .sx-bar").addEventListener("click", (e) => {
      const b = e.target.closest("[data-sxb]");
      if (!b) return;
      e.stopPropagation();
      if (b.dataset.sxb === "details") details(w.item || it);
      else if (b.dataset.sxb === "move") { startEdit(); host.querySelector(`[data-id="${it.id}"]`)?.focus({ preventScroll: true }); }
    });
    tools(w.el, it);
    return w;
  }
  function sync() {
    const keep = new Set(items.map((it) => it.id));
    for (const [id, w] of widgets) if (!keep.has(id)) { w.destroy(); w.el.remove(); widgets.delete(id); }
    for (const it of items) {
      let w = widgets.get(it.id);
      if (w && w.sig !== JSON.stringify([it.type, it.title, it.cfg])) { w.destroy(); w.el.remove(); widgets.delete(it.id); w = null; }
      if (!w) { w = build(it); widgets.set(it.id, w); host.appendChild(w.el); if (store.fleet) w.update(store.fleet, true); }
      w.item = it;
      position(w.el, it);
      w.el.classList.toggle("locked", !!it.locked);
      tools(w.el, it);
      if (editor) a11y(w.el, it);
    }
    // reading order in the page too (screen readers, narrow screens where widgets stack)
    [...items].sort((a, b) => a.y - b.y || a.x - b.x).forEach((it) => { const w = widgets.get(it.id); if (w && w.el !== host.lastElementChild) host.appendChild(w.el); });
    host.style.setProperty("--rows", Math.max(bottom(items), 1));
    emptyState();
  }
  function emptyState() {
    host.querySelector(".gl-empty")?.remove();
    if (items.length) return;
    const e = document.createElement("div");
    e.className = "gl-empty";
    e.innerHTML = `<p>${t(def.preset ? "glEmptyRo" : "glEmpty")}</p>${def.preset ? "" : `<button type="button" class="btn primary">${t("glAdd")}</button>`}`;
    e.querySelector("button")?.addEventListener("click", () => { if (!editor) startEdit(); add(); });
    host.appendChild(e);
  }

  // the small menu on every widget: in arrange mode settings and the rest, otherwise copy and enlarge
  function tools(el, it) {
    const box = el.querySelector(".w-tools");
    if (!box) return;
    box.innerHTML = `<button type="button" class="w-more" aria-haspopup="menu" aria-label="${t("glMenu")}: ${esc(it.title || autoTitle(it, def))}" title="${t("glMenu")}">⋯</button>`
      + (editor ? `${it.locked ? `<span class="w-lock" title="${t("glLocked")}">${LOCK}</span>` : ""}` : "");
    box.querySelector(".w-more").onclick = (e) => { e.stopPropagation(); menu(e.currentTarget, it); };
    el.querySelectorAll(".gl-rz, .gl-below, .gl-ui").forEach((x) => x.remove());
    if (editor && !it.locked) {
      // lit corners (drag a corner: width and height together) and a dot on each side (drag: that side; click: fold it)
      el.insertAdjacentHTML("beforeend", frameHtml(esc(it.title || autoTitle(it, def))).replace('class="sx-ui"', 'class="sx-ui gl-ui"')
        .replace('class="sx-k k-tl"', 'class="sx-k k-tl" data-rz="nw"').replace('class="sx-k k-tr"', 'class="sx-k k-tr" data-rz="ne"')
        .replace('class="sx-k k-bl"', 'class="sx-k k-bl" data-rz="sw"').replace('class="sx-k k-br"', 'class="sx-k k-br" data-rz="se"')
        .replace(/data-side="(\w)"/g, 'data-side="$1" data-rz="$1"'));
      el.querySelector(".gl-ui .sx-size").textContent = t("glSizeBadge", { w: it.w, h: it.h });
    }
    if (editor && !def.preset) {
      el.insertAdjacentHTML("beforeend", `<button type="button" class="gl-below" title="${t("glAddBelow")}" aria-label="${t("glAddBelow")}">+</button>`);
      el.querySelector(".gl-below").onclick = (e) => { e.stopPropagation(); add({ x: it.x, y: it.y + it.h }); };
    }
  }
  function a11y(el, it) {
    el.tabIndex = 0;
    el.setAttribute("role", "group");
    el.setAttribute("aria-roledescription", t("glWidget"));
    el.setAttribute("aria-label", t("glA11y", { name: it.title || autoTitle(it, def), x: it.x + 1, y: it.y + 1, w: it.w, h: it.h })
      + (it.locked ? ". " + t("glLocked") : ". " + t("glKeys")));
  }

  function menu(btn, it) {
    document.querySelector(".gl-menu")?.remove();
    const m = document.createElement("div");
    m.className = "gl-menu"; m.setAttribute("role", "menu");
    const mine = (store.dashboards?.mine || []).filter((d) => d.id !== def.id);
    const rows = editor && def.preset
      ? [["details", t("sxDetails")], ["big", t("fcOpen")], ["copy", t("glCopyTo"), !mine.length]]
      : editor
      ? [["set", t("glSettings")], ["dup", t("glDuplicate")], ["copy", t("glCopyTo"), !mine.length], ["lock", t(it.locked ? "glUnlock" : "glLock")], ["del", t("glRemove"), it.locked]]
      : [["details", t("sxDetails")], ["big", t("fcOpen")], ["copy", t("glCopyTo"), !mine.length]];
    m.innerHTML = rows.map(([k, l, off]) => `<button type="button" role="menuitem" data-m="${k}" ${off ? "disabled" : ""}>${l}</button>`).join("")
      + (!mine.length ? `<p class="mini">${t("glNoOther")}</p>` : "");
    document.body.appendChild(m);
    const r = btn.getBoundingClientRect();
    m.style.top = `${r.bottom + window.scrollY + 4}px`;
    m.style.left = `${Math.min(r.right - m.offsetWidth, window.innerWidth - m.offsetWidth - 8) + window.scrollX}px`;
    m.querySelector("button:not([disabled])")?.focus();
    const close = () => { m.remove(); document.removeEventListener("pointerdown", out, true); document.removeEventListener("keydown", esc_, true); };
    const out = (e) => { if (!m.contains(e.target)) close(); };
    const esc_ = (e) => {
      if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); btn.focus(); }
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        const bs = [...m.querySelectorAll("button:not([disabled])")], i = bs.indexOf(document.activeElement);
        bs[(i + (e.key === "ArrowDown" ? 1 : bs.length - 1)) % bs.length]?.focus();
      }
    };
    document.addEventListener("pointerdown", out, true);
    document.addEventListener("keydown", esc_, true);
    m.querySelectorAll("[data-m]").forEach((b) => (b.onclick = () => { close(); act(b.dataset.m, it); }));
  }

  function act(k, it) {
    if (k === "big") return focusItem(it);
    if (k === "details") return details(it);
    if (k === "copy") return copyTo(it);
    if (k === "set") {
      return openPicker({ def, vars: () => vars, item: it, onDone: (n) => editor.set(items.map((x) => (x.id === it.id ? n : x)), "settings") });
    }
    if (k === "dup") {
      const c = { ...it, cfg: { ...it.cfg }, id: newId(), locked: false };
      const right = it.x + it.w * 2 <= COLS ? { x: it.x + it.w, y: it.y } : { x: it.x, y: it.y + it.h };
      return editor.set(insert(items, c, right), "duplicate");
    }
    if (k === "rooms") {                  // one copy per room, side by side, below everything else
      const rooms = [...new Set((store.fleet?.machines || []).map((m) => m.room))];
      const name = it.title || autoTitle(it, def);
      let out = items, x = 0, y = bottom(items);
      for (const r of rooms) {
        if (x + it.w > COLS) { x = 0; y += it.h; }
        out = insert(out, { ...it, id: newId(), locked: false, title: `${name} · ${roomName(r)}`.slice(0, 40), cfg: { ...it.cfg, source: "room:" + r } }, { x, y });
        x += it.w;
      }
      toast(t("glRepeated", { n: rooms.length }));
      return editor.set(out, "repeat");
    }
    if (k === "lock") return editor.set(items.map((x) => (x.id === it.id ? { ...x, locked: !x.locked } : x)), "lock");
    if (k === "del") {
      editor.set(items.filter((x) => x.id !== it.id), "remove");
      toast(t("glRemoved"));
    }
  }

  function copyTo(it) {
    const mine = (store.dashboards?.mine || []).filter((d) => d.id !== def.id);
    openFocus({
      title: t("glCopyTitle"), sub: it.title || autoTitle(it, def),
      mount(body) {
        body.innerHTML = `<div class="gl-copy"><p class="mini">${t("glCopyHint")}</p><ul>${mine.map((d) => `<li><button type="button" class="btn" data-to="${d.id}">${esc(d.name)}</button></li>`).join("")}</ul><p class="mini" id="glCopyMsg" role="status"></p></div>`;
        body.querySelectorAll("[data-to]").forEach((b) => (b.onclick = async () => {
          const r = await api("/api/dashboards/copy_widget", { widget: { ...it, locked: false }, to: b.dataset.to });
          if (r.ok) {
            setDashboards(r.data);
            closeFocus();
            toast(t("glCopied", { name: r.data.dashboard.name }));
          } else body.querySelector("#glCopyMsg").textContent = t("bErr_" + r.data.error);
        }));
      },
    });
  }

  // "Details": what the widget shows, its settings, and every PC behind the number, live.
  function details(it) {
    const name = it.title || autoTitle(it, def);
    openFocus({
      title: name, sub: def.preset ? t("db_" + def.id) : def.name, wide: true,
      mount(body) {
        const draw = () => {
          const f = store.fleet;
          const ms = f ? machinesFor(it, def, f, vars) : [];
          const c = it.cfg || {}, m = METRIC[c.metric];
          const rows = [[t("sxdType"), esc(t("w_" + it.type))]];
          if (m) {
            const a = aggregate(ms, c);
            rows.push([t("sxdData"), esc(t("met_" + c.metric))], [t("sxdAgg"), esc(t("agg_" + (c.agg || "avg")))],
              [t("sxdNow"), a.v == null ? "·" : `<b>${a.count ? a.v : fmt(c.metric, a.v)}</b>${a.who ? ` · ${esc(a.who.name)}` : ""}${a.count ? ` ${t("wOfN", { n: a.n })}` : ""}`]);
            if (c.warn != null || c.crit != null) rows.push([t("sxdLimits"), `${c.warn != null ? t("sxdWarnAt", { v: c.warn }) : ""}${c.warn != null && c.crit != null ? " · " : ""}${c.crit != null ? t("sxdCritAt", { v: c.crit }) : ""}`]);
            if (it.type === "line") rows.push([t("sxdRange"), esc(t("rngL_" + (c.range && c.range !== "dash" ? c.range : vars.range)))]);
          }
          rows.push([t("sxdSource"), `${esc(sourceText(it, vars))} · ${t("sxdPcsN", { n: ms.length })}`],
            [t("sxdPlace"), t("glA11y", { name: "", x: it.x + 1, y: it.y + 1, w: it.w, h: it.h }).replace(/^[\s:,.]+/, "")]);
          if (it.locked) rows.push([t("glLocked"), "✓"]);
          const key = m ? c.metric : null;
          const list = [...ms].sort((a, b) => key ? (m.get(b) ?? -1) - (m.get(a) ?? -1) : ({ crit: 0, warn: 1, ok: 2, grey: 3 }[a.state] - { crit: 0, warn: 1, ok: 2, grey: 3 }[b.state]));
          const table = { head: [t("pcs"), t("sxdRoom"), t("sxdState"), ...(key ? [esc(t("met_" + key))] : [])],
            rows: list.slice(0, 25).map((x) => [`<a href="#/pc?name=${encodeURIComponent(x.name)}">${esc(x.name)}</a>`, esc(roomName(x.room)), `<span class="pillst ${x.state}">${esc(stateLabel(x.state, x))}</span>`,
              ...(key ? [m.get(x) == null ? "·" : `<b class="num">${fmt(key, m.get(x))}</b>`] : [])]),
            more: list.length > 25 ? t("sxdMore", { n: list.length - 25 }) : "", empty: t("wEmptyNone") };
          body.innerHTML = detailsHtml({ text: esc(t("wd_" + it.type)), rows, table: it.type === "text" || it.type === "clock" ? null : table, how: m ? t("sxh_widget") : "" });
          body.querySelector("[data-sxd=move]").onclick = () => { closeFocus(); setTimeout(() => { startEdit(); host.querySelector(`[data-id="${it.id}"]`)?.focus({ preventScroll: true }); }, 60); };
        };
        draw();
        return onFleet(() => draw());
      },
    });
  }

  function focusItem(it) {
    openFocus({
      title: it.title || autoTitle(it, def), sub: def.name,
      mount(body) {
        body.classList.add("db-grid", "focus-grid");
        const w = makeItem({ ...it, x: 0, y: 0, w: 12 }, def, { vars: () => vars });
        w.el.querySelector(".w-exp")?.remove();
        w.el.querySelector(".w-tools")?.remove();
        w.el.style.gridColumn = "1 / -1";
        w.el.classList.add("focused");
        body.appendChild(w.el);
        if (store.fleet) w.update(store.fleet, true);
        const off = onFleet((f) => w.update(f));
        return () => { off(); w.destroy(); };
      },
    });
  }

  // ---- variables: room, tag, time range. Every widget set to "as the dashboard" follows them.
  function drawVars() {
    const ms = groupOf(def, store.fleet);
    const rooms = [...new Set(ms.map((m) => m.room))].filter(Boolean).sort();
    const tags = [...new Set(ms.flatMap((m) => m.tags))].sort();
    const usesRange = items.some((it) => it.type === "line" && (!it.cfg.range || it.cfg.range === "dash"));
    varsHost.innerHTML = `<div class="dv" role="group" aria-label="${t("dvTitle")}"><span class="dv-l">${t("dvTitle")} ${help("dvars")}</span>
      <label><span>${t("dvRoom")}</span><select id="dvRoom"><option value="">${t("dvAll")}</option>${rooms.map((r) => `<option value="${esc(r)}" ${vars.room === r ? "selected" : ""}>${esc(roomName(r))}</option>`).join("")}</select></label>
      <label><span>${t("dvTag")}</span><select id="dvTag"><option value="">${t("dvAll")}</option>${tags.map((x) => `<option value="${esc(x)}" ${vars.tag === x ? "selected" : ""}>${esc(t("tag_" + x))}</option>`).join("")}</select></label>
      <div class="dv-r seg" role="group" aria-label="${t("dvRange")}">${store.dashboards.kit.ranges.map((r) => `<button type="button" data-r="${r}" aria-pressed="${vars.range === r}" class="${vars.range === r ? "on" : ""}">${t("rngS_" + r)}</button>`).join("")}</div>
      ${!usesRange ? `<span class="mini dv-note">${t("dvRangeNone")}</span>` : ""}
      ${vars.room || vars.tag ? `<button type="button" class="linkbtn" id="dvClear">${t("dvClear")}</button>` : ""}</div>`;
    varsHost.querySelector("#dvRoom").onchange = (e) => setVar("room", e.target.value);
    varsHost.querySelector("#dvTag").onchange = (e) => setVar("tag", e.target.value);
    varsHost.querySelectorAll("[data-r]").forEach((b) => (b.onclick = () => setVar("range", b.dataset.r)));
    varsHost.querySelector("#dvClear")?.addEventListener("click", () => { vars.room = ""; vars.tag = ""; setVar(); });
  }
  function setVar(k, v) {
    if (k) vars[k] = v;
    const q = new URLSearchParams(location.hash.split("?")[1] || "");
    for (const [key, name] of [["room", "vroom"], ["tag", "vtag"], ["range", "vrange"]]) {
      if (vars[key] && vars[key] !== (key === "range" ? "live" : "")) q.set(name, vars[key]); else q.delete(name);
    }
    replaceQuiet(`${location.hash.split("?")[0]}?${q}`);
    drawVars();
    refresh(store.fleet, true);
  }

  // ---- arranging
  function startEdit() {
    if (editor) return;
    if (store.status?.acting?.role === "viewer" && !def.preset) { toast(t("cxViewer")); return; }
    editor = new GridEditor(host, items, {
      sizing: (el, box, on) => {
        el.classList.toggle("gl-sizing", on);
        const tag = el.querySelector(".gl-ui .sx-size");
        if (tag && box) tag.textContent = t("glSizeBadge", { w: box.w, h: box.h });
      },
      dotClick: (it, side) => toggleSide(it, side),
      row: ROW, gap: GAP, min: minOf, addHere: t("glAddHere"),
      onChange: (next) => { items = next; sync(); drawEditBar(); drawVars(); },
      onAdd: (at) => add(at),
      announce: (txt) => { live.textContent = txt; },
      say: (kind, it, box) => t("gl_" + kind, { name: it.title || autoTitle(it, def), x: box.x + 1, y: box.y + 1, w: box.w, h: box.h }),
    });
    host.classList.add("editing");
    sync();
    drawEditBar();
    document.addEventListener("keydown", keys);
    window.addEventListener("beforeunload", guard);
    live.textContent = t("glEditOn");
  }
  // A click on a side dot: left or right stretches the widget to that edge (and back), top or bottom folds it to its smallest height (and back).
  const prevBox = new Map();
  function toggleSide(it, side) {
    const min = minOf(it.type), k = store.dashboards?.kit?.types[it.type], was = prevBox.get(it.id + side);
    let box = { x: it.x, y: it.y, w: it.w, h: it.h };
    if (side === "e") box = was && it.x + it.w >= COLS ? { ...box, w: was.w } : { ...box, w: COLS - it.x };
    if (side === "w") box = was && it.x === 0 ? { ...box, x: was.x, w: was.w } : { ...box, x: 0, w: it.x + it.w };
    if (side === "n" || side === "s") box = it.h > min.h ? { ...box, h: min.h } : { ...box, h: was?.h || Math.max(k?.h || min.h + 2, min.h + 1) };
    if (box.w === it.w && box.x === it.x && box.h === it.h) return;
    prevBox.set(it.id + side, { x: it.x, w: it.w, h: it.h });
    editor.set(place(items, it.id, box, min), "resize");
    const now = editor.items.find((x) => x.id === it.id);
    live.textContent = t("gl_resized", { name: it.title || autoTitle(it, def), x: now.x + 1, y: now.y + 1, w: now.w, h: now.h });
  }

  function stopEdit(keepChanges) {
    if (!editor) return;
    if (!keepChanges) items = JSON.parse(saved);
    editor.destroy();
    editor = null;
    host.classList.remove("editing");
    widgets.forEach((w) => { w.el.removeAttribute("tabindex"); w.el.removeAttribute("role"); w.el.removeAttribute("aria-label"); w.el.removeAttribute("aria-roledescription"); });
    document.removeEventListener("keydown", keys);
    window.removeEventListener("beforeunload", guard);
    sync();
    drawVars();
    const q = new URLSearchParams(location.hash.split("?")[1] || "");
    if (q.has("arrange")) { q.delete("arrange"); replaceQuiet(`${location.hash.split("?")[0]}?${q}`); }
    opts.restoreActions();
  }
  const dirty = () => JSON.stringify(items) !== saved || false;
  const guard = (e) => { if (editor && dirty()) { e.preventDefault(); e.returnValue = ""; } };
  function keys(e) {
    if (e.target.closest?.("input, textarea, select, .focus-veil, .ctx")) return;
    const k = e.key.toLowerCase();
    if (e.key === "Escape" && !editor.held) {
      e.preventDefault();
      if (editor.cancelDrag) { editor.cancelDrag(); live.textContent = t("gl_cancelled", { name: "" }); return; }
      const changed = dirty();
      stopEdit(false);
      if (changed) toast(t("sxCancelled"));
      return;
    }
    if ((e.ctrlKey || e.metaKey) && k === "z" && !e.shiftKey) { e.preventDefault(); if (!editor.back()) live.textContent = t("glNothingUndo"); else live.textContent = t("glUndone"); }
    else if ((e.ctrlKey || e.metaKey) && (k === "y" || (k === "z" && e.shiftKey))) { e.preventDefault(); if (!editor.forward()) live.textContent = t("glNothingRedo"); else live.textContent = t("glRedone"); }
  }
  function drawEditBar() {
    const n = items.length, max = store.dashboards.kit.max_items;
    setActions(`<span class="own-chip gl-chip sx-chip">${SXI.grip} ${t("glEditing")}</span>${help("arrange")}<span class="mini gl-hint">${t("glHint")}</span>${dirty() ? `<span class="gl-dirty">${t("glUnsaved")}</span>` : ""}`, [
      ...(def.preset ? [] : [{ id: "glAddBtn", label: "+ " + t("glAddShort"), kind: "primary", run: () => add(), disabled: n >= max, title: n >= max ? t("bErr_too_many_widgets") : t("glAddTitle") }]),
      { id: "glUndo", label: t("glUndo"), run: () => editor.back(), disabled: !editor.undo.length, title: "Ctrl+Z" },
      { id: "glRedo", label: t("glRedo"), run: () => editor.forward(), disabled: !editor.redo.length, title: "Ctrl+Y" },
      ...(def.preset ? [{ id: "glReset", label: t("sxReset"), run: resetPreset, disabled: !def.arranged && !dirty(), title: t("sxResetTitle") }] : []),
      { id: "glCancel", label: t("sxCancel"), kind: "ghost", run: () => { const c = dirty(); stopEdit(false); if (c) toast(t("sxCancelled")); }, title: "Esc" },
      { id: "glSave", label: t("sxDone"), kind: "primary", run: () => (dirty() ? save() : stopEdit(true)), title: t("glSaveTitle") },
    ]);
  }
  function add(at, pick) {
    if (items.length >= store.dashboards.kit.max_items) { toast(t("bErr_too_many_widgets")); return; }
    if (!editor) startEdit();
    openPicker({
      def, vars: () => vars, at, pick,
      onDone: (it) => {
        editor.set(insert(items, it, at || null), "add");
        live.textContent = t("glAdded", { name: it.title || autoTitle(it, def) });
        requestAnimationFrame(() => {
          const el = host.querySelector(`[data-id="${it.id}"]`);
          el?.scrollIntoView({ block: "nearest", behavior: "smooth" });
          el?.focus();
        });
      },
    });
  }
  // a built-in dashboard: the layout is this person's own copy, "Reset to default" forgets it
  // one key per tab: "dash:quality" is the Overview tab, "dash:quality~perf" its Performance tab
  const pageKey = () => "dash:" + def.id + (def.tab && def.tab !== "main" ? "~" + def.tab : "");
  async function resetPreset() {
    const r = await api("/api/page_layouts/save", { page: pageKey(), reset: true });
    if (!r.ok) { toast(t("sxErr")); return; }
    const d = await api("/api/dashboards");
    const fresh = d.ok ? d.data.presets.find((p) => p.id === def.id)?.tabs?.find((x) => x.id === (def.tab || "main")) : null;
    items = copyItems((fresh || def).layout.items); saved = JSON.stringify(items); def.arranged = false;
    if (fresh) def.layout = fresh.layout;
    if (d.ok) setDashboards(d.data);
    toast(t("sxResetDone"));
    stopEdit(true);
  }
  async function save() {
    if (def.preset) {
      const r = await api("/api/page_layouts/save", { page: pageKey(), layout: { v: 2, vars: { ...vars }, items } });
      if (!r.ok) { toast(t(r.data?.error ? "bErr_" + r.data.error : "sxErr")); return; }
      items = copyItems(r.data.layout.items); saved = JSON.stringify(items); def.layout = r.data.layout; def.arranged = true;
      toast(t("sxSaved"));
      stopEdit(true);
      const d = await api("/api/dashboards");
      if (d.ok) setDashboards(d.data);
      return;
    }
    const mine = { v: 2, vars: { ...vars }, items }, onMain = !def.tab || def.tab === "main";
    const body = { id: def.id, rev: def.rev, name: def.name, select: def.select, place: def.place, icon: def.icon, review: def.review,
      layout: onMain ? mine : def.mainLayout,
      ...(def.tabs ? { tabs: packTabs(def.tabs.map((x) => (x.id === def.tab && !onMain ? { ...x, own: true, layout: mine } : x))) } : {}) };
    const r = await api("/api/dashboards/save", body);
    if (r.status === 409) { toast(t("bErr_changed_elsewhere")); stopEdit(true); setDashboards(r.data); return; }
    if (!r.ok) { toast(t("bErr_" + r.data.error)); return; }
    const back = onMain ? r.data.dashboard.layout : (r.data.dashboard.tabs || []).find((x) => x.id === def.tab)?.layout || mine;
    items = copyItems(back.items);
    saved = JSON.stringify(items);
    def.layout = back;
    toast(t("glSaved"));
    stopEdit(true);
    setDashboards(r.data);
  }

  let varsSig = "";
  function refresh(f, force) {
    if (!f) return;
    const ms = groupOf(def, f), sig = [...new Set(ms.map((m) => m.room))].sort() + "|" + [...new Set(ms.flatMap((m) => m.tags))].sort();
    if (sig !== varsSig && store.dashboards?.kit) { varsSig = sig; drawVars(); }      // rooms and tags known once the fleet is in
    widgets.forEach((w) => w.update(f, force));
  }

  sync();
  if (store.dashboards?.kit) drawVars();
  if (p.get("arrange") === "1") {
    startEdit();
    if (p.get("add") === "1") add(null, p.get("pick"));     // a link straight to the picker (&pick= a ready widget)
  }

  // the right-click menu on this dashboard
  const cellAt = (x, y) => {
    const r = host.getBoundingClientRect(), cw = (r.width - GAP * (COLS - 1)) / COLS + GAP;
    return { x: Math.max(0, Math.min(COLS - 3, Math.floor((x - r.left) / cw))), y: Math.max(0, Math.floor((y - r.top) / (ROW + GAP))) };
  };
  let lastPoint = null;
  const onCtx = (e) => { lastPoint = { x: e.clientX, y: e.clientY }; };
  host.addEventListener("contextmenu", onCtx, true);
  const offCtx = addCtx({
    find(target) {
      if (!host.isConnected || !target.closest?.(".dbs, #content")) return null;
      const readOnly = store.status?.acting?.role === "viewer";
      const at = lastPoint && host.contains(target) ? cellAt(lastPoint.x, lastPoint.y) : null;
      lastPoint = null;
      const canEdit = !readOnly && !def.preset;
      const create = canEdit ? { widget: () => add(at), note: () => add(at, "note") } : {};
      const page = [{ label: editor ? t("sxDone") : t("glArrange"), icon: SXI.grip, run: () => (editor ? (dirty() ? save() : stopEdit(true)) : startEdit()) }];
      if (def.preset && def.arranged) page.push({ label: t("sxReset"), run: resetPreset });
      const el = target.closest?.("[data-id]");
      if (!el || !host.contains(el)) return { create, page };
      const it = items.find((x) => x.id === el.dataset.id);
      if (!it) return { create, page };
      const name = it.title || autoTitle(it, def);
      return {
        title: esc(name), create, page,
        actions: [
          { label: t("sxDetails"), icon: SXI.info, run: () => details(it) },
          { label: t("sxMove"), icon: SXI.grip, run: () => { startEdit(); host.querySelector(`[data-id="${it.id}"]`)?.focus({ preventScroll: true }); } },
          { label: t("fcOpen"), icon: SXI.expand, run: () => focusItem(it) },
          { label: t("glDuplicate"), disabled: !canEdit, title: canEdit ? "" : t("cxDupBuiltin"), run: () => { startEdit(); act("dup", it); } },
          ...(canEdit ? [{ label: t("glSettings"), run: () => { startEdit(); act("set", items.find((x) => x.id === it.id)); } }] : []),
          ...(canEdit && "source" in (it.cfg || {}) ? [{ label: t("glRepeatRooms"), title: t("glRepeatRoomsT"), run: () => { startEdit(); act("rooms", items.find((x) => x.id === it.id)); } }] : []),
          { label: t("glCopyTo"), disabled: !(store.dashboards?.mine || []).some((d) => d.id !== def.id), run: () => copyTo(it) },
          { label: t("cxAsk"), run: () => { location.hash = `#/support?cat=general&subject=${encodeURIComponent(t("cxAskSubject", { what: name, page: def.preset ? t("db_" + def.id) : def.name }))}`; } },
        ],
      };
    },
  });

  return {
    refresh,
    edit: startEdit,
    editing: () => !!editor,
    vars: () => vars,
    destroy() {
      if (editor) { editor.destroy(); document.removeEventListener("keydown", keys); window.removeEventListener("beforeunload", guard); }
      widgets.forEach((w) => w.destroy());
      live.remove();
      offCtx();
      host.removeEventListener("contextmenu", onCtx, true);
      host.classList.remove("gl", "editing");
      document.querySelector(".gl-menu")?.remove();
    },
  };
}

const LOCK = '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2"><rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 018 0v3"/></svg>';
