// The dashboard grid: 12 columns, rows of fixed height. Pure layout rules first (no page needed, so they
// can be tested on their own), then the editor that moves widgets with the mouse, touch or keyboard.
//
// Rules, the same as the server's `settle` (layout.py):
//  * widgets never overlap; a widget dropped on others pushes them down, and they push the ones below them;
//  * everything not locked then floats up as far as it can (no holes);
//  * a locked widget never moves, and nothing can be dropped on it.

export const COLS = 12;

export function collide(a, b) {
  return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
}

export const copyItems = (items) => items.map((it) => ({ ...it, cfg: { ...(it.cfg || {}) } }));

export function clampBox(box, min = { w: 1, h: 1 }) {
  const w = Math.max(min.w, Math.min(COLS, Math.round(box.w)));
  const h = Math.max(min.h, Math.min(12, Math.round(box.h)));
  const x = Math.max(0, Math.min(COLS - w, Math.round(box.x)));
  const y = Math.max(0, Math.round(box.y));
  return { x, y, w, h };
}

// Float every unlocked widget up as far as it can, top to bottom.
export function compact(items) {
  const order = [...items].sort((a, b) => a.y - b.y || a.x - b.x);
  for (const it of order) {
    if (it.locked) continue;
    while (it.y > 0) {
      it.y--;
      if (items.some((o) => o !== it && collide(it, o))) { it.y++; break; }
    }
  }
  return items;
}

// Push everything that overlaps `moved` down, and whatever those hit, and so on.
function pushDown(items, moved) {
  // A widget hit low (the moved one's middle is below its middle) goes above the moved one when it fits there:
  // that is how two widgets swap. Otherwise it is pushed below.
  const mid = (o) => o.y + o.h / 2;
  for (const o of items) {
    if (o === moved || o.locked || !collide(moved, o) || mid(moved) < mid(o)) continue;
    const up = { ...o, y: moved.y - o.h };
    if (up.y >= 0 && !items.some((x) => x !== o && collide(up, x))) o.y = up.y;
  }
  const queue = [moved];
  let guard = 0;
  while (queue.length && guard++ < 2000) {
    const q = queue.shift();
    for (const o of items) {
      if (o === q || o === moved || o.locked || !collide(q, o)) continue;
      o.y = q.y + q.h;
      queue.push(o);
    }
  }
  // a pushed widget that landed on a locked one goes below it
  for (const o of items) {
    if (o.locked || o === moved) continue;
    let lock;
    while ((lock = items.find((l) => l.locked && collide(o, l)))) o.y = lock.y + lock.h;
  }
}

// The layout after giving widget `id` a new box. Returns a new list; the input is not changed.
// The moved widget skips over locked widgets (goes below them) rather than covering them.
export function place(items, id, box, min) {
  const out = copyItems(items);
  const it = out.find((x) => x.id === id);
  if (!it || it.locked) return out;
  const was = { x: it.x, y: it.y, w: it.w, h: it.h };
  Object.assign(it, clampBox(box, min));
  let lock;
  while ((lock = out.find((l) => l !== it && l.locked && collide(it, l)))) it.y = lock.y + lock.h;
  // Moved onto one widget of the same size: the two swap places (only a move, not a resize).
  const hits = out.filter((o) => o !== it && collide(it, o));
  if (hits.length === 1 && !hits[0].locked && was.w === it.w && was.h === it.h && hits[0].w === it.w && hits[0].h === it.h
      && Math.abs(hits[0].x - it.x) + Math.abs(hits[0].y - it.y) <= Math.max(it.w, it.h) / 2 + 1) {
    const other = hits[0], back = { ...other, x: was.x, y: was.y };
    if (!out.some((o) => o !== it && o !== other && collide(back, o))) {
      Object.assign(it, { x: other.x, y: other.y });
      Object.assign(other, { x: was.x, y: was.y });
      compact(out);
      return out;
    }
  }
  pushDown(out, it);
  compact(out);              // no holes: the placeholder shows where it really lands
  return out;
}

// A new widget at `at` (x, y), pushing others down. Without `at`: the first row where it fits, at the bottom.
export function insert(items, item, at) {
  const out = copyItems(items);
  const it = { ...item };
  if (at) { it.x = at.x; it.y = at.y; } else { it.x = 0; it.y = bottom(out); }
  Object.assign(it, clampBox(it));
  out.push(it);
  return place(out, it.id, it);
}

export const bottom = (items) => items.reduce((m, it) => Math.max(m, it.y + it.h), 0);

// Is this cell free (for the "+ Add here" ghost)?
export function freeAt(items, box) {
  return box.x >= 0 && box.x + box.w <= COLS && !items.some((o) => collide(box, o));
}

// Edges another widget shares with `box`, for the alignment guides.
export function guides(items, box, id) {
  const v = new Set(), h = new Set();
  for (const o of items) {
    if (o.id === id) continue;
    for (const e of [o.x, o.x + o.w]) if (e === box.x || e === box.x + box.w) v.add(e);
    for (const e of [o.y, o.y + o.h]) if (e === box.y || e === box.y + box.h) h.add(e);
  }
  return { v: [...v], h: [...h] };
}

// --------------------------------------------------------------------- the editor
// grid: the element holding the widgets (CSS grid, 12 columns). Each widget element has data-id.
// opts: { row, gap, min(type) -> {w, h}, onChange(items, why), announce(text), label(item) }
export class GridEditor {
  constructor(grid, items, opts) {
    this.grid = grid; this.items = copyItems(items); this.o = opts;
    this.undo = []; this.redo = [];
    this.ph = document.createElement("div"); this.ph.className = "gl-ph"; this.ph.hidden = true;
    this.ghost = document.createElement("button"); this.ghost.type = "button"; this.ghost.className = "gl-ghost"; this.ghost.hidden = true;
    this.ghost.innerHTML = `<span>+</span><b>${opts.addHere}</b>`;
    this.guideEl = document.createElement("div"); this.guideEl.className = "gl-guides";
    grid.append(this.ph, this.ghost, this.guideEl);
    this.grid.classList.add("editing");
    this._down = (e) => this.down(e);
    this._hover = (e) => this.hover(e);
    this._key = (e) => this.key(e);
    grid.addEventListener("pointerdown", this._down);
    grid.addEventListener("pointermove", this._hover);
    grid.addEventListener("pointerleave", () => (this.ghost.hidden = true));
    grid.addEventListener("keydown", this._key);
    this.ghost.onclick = () => opts.onAdd?.(this.ghostAt);
    this.apply();
  }

  destroy() {
    this.grid.removeEventListener("pointerdown", this._down);
    this.grid.removeEventListener("pointermove", this._hover);
    this.grid.removeEventListener("keydown", this._key);
    this.ph.remove(); this.ghost.remove(); this.guideEl.remove();
    this.grid.classList.remove("editing");
  }

  metrics() {
    const r = this.grid.getBoundingClientRect(), gap = this.o.gap;
    return { r, cw: (r.width - gap * (COLS - 1)) / COLS + gap, rh: this.o.row + gap };
  }

  // put every widget element where its item says
  apply(items = this.items) {
    for (const it of items) {
      const el = this.grid.querySelector(`[data-id="${it.id}"]`);
      if (!el) continue;
      el.style.gridColumn = `${it.x + 1} / span ${it.w}`;
      el.style.gridRow = `${it.y + 1} / span ${it.h}`;
      el.classList.toggle("locked", !!it.locked);
    }
    this.grid.style.setProperty("--rows", Math.max(bottom(items) + 2, 4));
  }

  set(items, why) {
    this.undo.push(copyItems(this.items));
    if (this.undo.length > 100) this.undo.shift();
    this.redo = [];
    this.items = copyItems(items);
    this.apply();
    this.o.onChange?.(this.items, why);
  }

  back() {
    if (!this.undo.length) return false;
    this.redo.push(copyItems(this.items));
    this.items = this.undo.pop();
    this.apply(); this.o.onChange?.(this.items, "undo");
    return true;
  }

  forward() {
    if (!this.redo.length) return false;
    this.undo.push(copyItems(this.items));
    this.items = this.redo.pop();
    this.apply(); this.o.onChange?.(this.items, "redo");
    return true;
  }

  showPh(box) {
    this.ph.hidden = !box;
    if (!box) return;
    this.ph.style.gridColumn = `${box.x + 1} / span ${box.w}`;
    this.ph.style.gridRow = `${box.y + 1} / span ${box.h}`;
  }

  showGuides(g) {
    const { cw, rh } = this.metrics(), gap = this.o.gap;
    this.guideEl.innerHTML = (g ? g.v.map((x) => `<i class="gv" style="left:${x * cw - (x ? gap / 2 : 0)}px"></i>`).join("")
      + g.h.map((y) => `<i class="gh" style="top:${y * rh - (y ? gap / 2 : 0)}px"></i>`).join("") : "");
  }

  // ---- mouse and touch
  down(e) {
    if (e.button !== 0) return;
    const el = e.target.closest("[data-id]");
    const rz = e.target.closest("[data-rz]");
    // the whole widget is a handle while arranging (its content does not take clicks then); buttons stay buttons
    if (!el || !this.grid.contains(el) || (!rz && e.target.closest("button, a, input, select, textarea, .w-tools, .sx-bar"))) return;
    const it = this.items.find((x) => x.id === el.dataset.id);
    if (!it || it.locked) return;
    e.preventDefault();
    el.focus?.({ preventScroll: true });
    const { r, cw, rh } = this.metrics(), start = { ...it }, sx = e.clientX, sy = e.clientY;
    const mode = rz ? rz.dataset.rz : "move", min = this.o.min(it.type);
    let preview = this.items, box = start, moved = false;
    const move = (ev) => {
      if (!moved && Math.hypot(ev.clientX - sx, ev.clientY - sy) < 4) return;
      if (!moved) { moved = true; el.classList.add(mode === "move" ? "dragging" : "resizing"); }
      const dx = (ev.clientX - sx) / cw, dy = (ev.clientY - sy) / rh;
      if (mode === "move") {
        box = { ...start, x: start.x + dx, y: start.y + dy };
        el.style.transform = `translate(${ev.clientX - sx}px, ${ev.clientY - sy}px)`;
      } else {
        box = { ...start };
        if (mode.includes("e")) box.w = start.w + dx;
        if (mode.includes("s")) box.h = start.h + dy;
        if (mode.includes("w")) { const nw = Math.max(min.w, start.w - Math.round(dx)); box.x = start.x + start.w - nw; box.w = nw; }
        if (mode.includes("n")) { const nh = Math.max(min.h, Math.min(12, start.h - Math.round(dy))); box.y = Math.max(0, start.y + start.h - nh); box.h = start.y + start.h - box.y; }
      }
      box = clampBox(box, min);
      preview = place(this.items, it.id, box, min);
      const landed = preview.find((x) => x.id === it.id);
      this.apply(preview.filter((x) => x.id !== it.id));
      if (mode !== "move") { el.style.gridColumn = `${landed.x + 1} / span ${landed.w}`; el.style.gridRow = `${landed.y + 1} / span ${landed.h}`; }
      this.showPh(landed);
      this.showGuides(guides(preview, landed, it.id));
      this.o.sizing?.(el, landed, true);
    };
    const up = () => {
      document.removeEventListener("pointermove", move);
      document.removeEventListener("pointerup", up);
      document.removeEventListener("pointercancel", up);
      this.cancelDrag = null;
      el.classList.remove("dragging", "resizing");
      el.style.transform = "";
      this.showPh(null); this.showGuides(null);
      this.o.sizing?.(el, null, false);
      if (!moved) { if (rz && rz.dataset.side) this.o.dotClick?.(it, rz.dataset.side); return; }
      const landed = preview.find((x) => x.id === it.id);
      if (landed && (landed.x !== start.x || landed.y !== start.y || landed.w !== start.w || landed.h !== start.h)) {
        this.set(preview, mode === "move" ? "move" : "resize");
        this.o.announce?.(this.o.say(mode === "move" ? "moved" : "resized", it, landed));
      } else this.apply();
    };
    document.addEventListener("pointermove", move);
    document.addEventListener("pointerup", up);
    document.addEventListener("pointercancel", up);
    // Esc while dragging: the widget goes back where it was
    this.cancelDrag = () => { preview = this.items; document.removeEventListener("pointermove", move); document.removeEventListener("pointerup", up); document.removeEventListener("pointercancel", up);
      el.classList.remove("dragging", "resizing"); el.style.transform = ""; this.showPh(null); this.showGuides(null); this.o.sizing?.(el, null, false); this.apply(); this.cancelDrag = null; };
  }

  // the "+ Add here" ghost over empty space
  hover(e) {
    if (e.target !== this.grid && e.target !== this.ghost && !this.ghost.contains(e.target)) { if (e.target.closest("[data-id]")) this.ghost.hidden = true; return; }
    if (e.target !== this.grid) return;
    const { r, cw, rh } = this.metrics();
    const box = { x: Math.floor((e.clientX - r.left) / cw), y: Math.floor((e.clientY - r.top) / rh), w: 3, h: 2 };
    box.x = Math.min(box.x, COLS - box.w);
    if (!freeAt(this.items, box)) { box.w = 2; box.h = 1; if (!freeAt(this.items, box)) { this.ghost.hidden = true; return; } }
    this.ghostAt = { x: box.x, y: box.y };
    this.ghost.style.gridColumn = `${box.x + 1} / span ${box.w}`;
    this.ghost.style.gridRow = `${box.y + 1} / span ${box.h}`;
    this.ghost.hidden = false;
  }

  // ---- keyboard: Enter or Space picks a widget up, arrows move it, Shift+arrows resize, Enter drops, Esc puts it back
  key(e) {
    const el = e.target.closest?.("[data-id]");
    if (!el || e.target !== el) return;
    const it = this.items.find((x) => x.id === el.dataset.id);
    if (!it) return;
    const min = this.o.min(it.type);
    if (!this.held) {
      if ((e.key === "Enter" || e.key === " ") && !it.locked) {
        e.preventDefault();
        this.held = { id: it.id, was: copyItems(this.items) };
        el.classList.add("held"); el.setAttribute("aria-pressed", "true");
        this.o.announce?.(this.o.say("grabbed", it, it));
      }
      return;
    }
    if (this.held.id !== it.id) return;
    const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (step) {
      e.preventDefault();
      const box = e.shiftKey ? { ...it, w: it.w + step[0], h: it.h + step[1] } : { ...it, x: it.x + step[0], y: it.y + step[1] };
      this.items = place(this.items, it.id, box, min);
      this.apply();
      const now = this.items.find((x) => x.id === it.id);
      this.o.announce?.(this.o.say(e.shiftKey ? "size" : "pos", now, now));
      el.focus();
      return;
    }
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      const after = this.items;
      this.items = this.held.was;
      this.set(after, "keyboard");
      el.classList.remove("held"); el.setAttribute("aria-pressed", "false");
      this.o.announce?.(this.o.say("dropped", it, after.find((x) => x.id === it.id)));
      this.held = null;
      el.focus();
    } else if (e.key === "Escape") {
      e.preventDefault();
      this.items = this.held.was;
      this.apply();
      el.classList.remove("held"); el.setAttribute("aria-pressed", "false");
      this.o.announce?.(this.o.say("cancelled", it, it));
      this.held = null;
      el.focus();
    }
  }
}
