// The honeycomb: pointy-top hexagons on an offset lattice, sized to fit its box.
// Built once per set of tiles and box size; later snapshots only update colours,
// labels and bars, so hover and animations stay smooth.

const HEX_RATIO = 1.1547; // height / width of a pointy-top hexagon

// Row lengths for n tiles: a comb that grows from maxLen-3 to maxLen and then
// alternates maxLen-1 / maxLen, so neighbouring rows interlock.
export function rowsFor(n, maxLen) {
  const rows = [];
  let len = Math.max(2, maxLen - 3), sum = 0, grow = true, k = 0;
  while (sum < n) {
    rows.push(Math.min(len, n - sum));
    sum += rows[rows.length - 1];
    if (grow && len < maxLen) len++;
    else { grow = false; len = (k++ % 2 === 0) ? maxLen - 1 : maxLen; }
  }
  return rows;
}

export function bestLayout(n, width, height, gap, maxW = 128) {
  // the arrangement with the biggest hexagons, however small: a narrow box gets small hexagons, never
  // one long row that spills over its neighbours
  let best = { rows: rowsFor(n, 3), w: 0 };
  for (let maxLen = 3; maxLen <= 16; maxLen++) {
    const rows = rowsFor(n, maxLen);
    const longest = Math.max(...rows);
    const wByWidth = (width - gap * (longest - 1) - 8) / (longest + 0.5);
    const hUnits = (rows.length - 1) * 0.75 + 1; // in hex heights
    const wByHeight = (height - gap * 0.87 * (rows.length - 1) - 8) / (hUnits * HEX_RATIO);
    const w = Math.min(wByWidth, wByHeight, maxW);
    if (w > best.w) best = { rows, w: Math.floor(w) };
  }
  return { rows: best.rows, w: Math.max(8, best.w) };
}

// Rooms side by side (the whole fleet on one screen): one hexagon size for every room, the largest that
// lets all rooms fit the box without scrolling. Each room is its own comb, as tall as the box allows,
// with its name above it. Returns null when one comb would be better (a single group).
export const GROUP_HEAD = 26, GROUP_GAP = 26;
export function clusterLayout(sizes, width, height, gap, maxW = 128) {
  if (sizes.length < 2) return null;
  const H = height - GROUP_HEAD;
  for (let w = Math.floor(maxW); w >= 18; w--) {
    const h = w * HEX_RATIO, sx = w + gap, sy = h * 0.75 + gap * 0.87;
    let total = GROUP_GAP * (sizes.length - 1), plan = [];
    for (const n of sizes) {
      let pick = null;
      for (let maxLen = 2; maxLen <= 24 && !pick; maxLen++) {
        const rows = rowsFor(n, maxLen);
        if ((rows.length - 1) * sy + h <= H) pick = rows;
      }
      if (!pick) { total = Infinity; break; }
      const longest = Math.max(...pick);
      const cw = (longest - 1) * sx + w + (pick.length > 1 ? sx / 2 : 0);
      plan.push({ rows: pick, cw });
      total += cw;
    }
    if (total <= width - 8) return { w, plan, total };
  }
  return null;
}

export class Honeycomb {
  constructor(el, { onClick, tooltip, gap = 7, maxW = 128, bars = true, groupHead } = {}) {
    this.el = el; this.onClick = onClick; this.tooltip = tooltip; this.gap = gap; this.maxW = maxW; this.bars = bars;
    this.groupHead = groupHead;   // (group, tiles) => html of a room's header; tiles carry .group to be drawn as rooms
    this.key = ""; this.tiles = [];
    this.inner = document.createElement("div");
    this.inner.className = "honey";
    this.tip = document.createElement("div");
    this.tip.className = "tip"; this.tip.style.display = "none";
    el.append(this.inner, this.tip);
    // A new size of the box needs a new layout. Drawing in the next frame keeps the observer out of a loop.
    this.roW = "";
    this.ro = new ResizeObserver((entries) => {
      const r = entries[0].contentRect, w = `${Math.round(r.width)}x${Math.round(r.height)}`;
      if (w === this.roW) return;
      this.roW = w;
      cancelAnimationFrame(this.roF);
      this.roF = requestAnimationFrame(() => { this.key = ""; this.render(this.tiles); });
    });
    this.ro.observe(el);
  }

  destroy() { this.ro.disconnect(); cancelAnimationFrame(this.roF); }

  render(tiles) {
    this.tiles = tiles;
    const W = this.el.clientWidth, H = this.el.clientHeight;
    const key = tiles.map((t) => t.key).join(",") + `|${W}x${H}`;
    if (key !== this.key) { this.build(tiles, W, H); this.key = key; }
    tiles.forEach((t, i) => this.update(this.nodes[i], t));
  }

  build(tiles, W, H) {
    const groups = [];
    for (const t of tiles) { const g = t.group ?? null; if (!groups.length || groups[groups.length - 1].g !== g) groups.push({ g, tiles: [] }); groups[groups.length - 1].tiles.push(t); }
    const cl = groups.length > 1 && groups.every((x) => x.g !== null) && clusterLayout(groups.map((x) => x.tiles.length), W, H, this.gap, this.maxW);
    if (cl) return this.buildGroups(groups, cl, W, H);
    const { rows, w } = bestLayout(tiles.length, W, H, this.gap, this.maxW);
    const h = Math.round(w * HEX_RATIO), sx = w + this.gap, sy = Math.round(h * 0.75 + this.gap * 0.87);
    const maxLen = Math.max(...rows);
    let k = 0, html = "", right = 0;
    rows.forEach((len, r) => {
      let half = maxLen - len;
      if (((half % 2) + 2) % 2 !== r % 2) half += 1;
      for (let c = 0; c < len && k < tiles.length; c++, k++) {
        const x = (half * sx) / 2 + c * sx, y = r * sy;
        right = Math.max(right, x + w);
        html += `<div class="hex-wrap" data-i="${k}" style="left:${x}px;top:${y}px;width:${w}px;height:${h}px">
          <div class="hex" style="width:${w}px;height:${h}px"><div class="nm"></div><div class="st"></div>
          ${this.bars ? `<div class="bars" style="width:${w * 0.56}px"><i></i><i></i><i></i></div>` : ""}<div class="big">+</div></div></div>`;
      }
    });
    const totalH = (rows.length - 1) * sy + h;
    this.inner.style.width = right + "px";
    this.inner.style.height = totalH + "px";
    this.inner.style.left = Math.max(0, Math.round((W - right) / 2)) + "px";
    this.inner.style.top = Math.max(0, Math.round((H - totalH) / 2)) + "px";
    this.inner.innerHTML = html;
    this.finish(w);
  }

  // rooms side by side: every comb the same hexagon size, centred, its name above it
  buildGroups(groups, cl, W, H) {
    const w = cl.w, h = Math.round(w * HEX_RATIO), sx = w + this.gap, sy = Math.round(h * 0.75 + this.gap * 0.87);
    let k = 0, html = "", left = 0, bottom = 0;
    groups.forEach((grp, gi) => {
      const { rows, cw } = cl.plan[gi], maxLen = Math.max(...rows);
      html += `<div class="hg-head" style="left:${left}px;width:${Math.round(cw)}px">${this.groupHead ? this.groupHead(grp.g, grp.tiles) : grp.g}</div>`;
      let j = 0;
      rows.forEach((len, r) => {
        let half = maxLen - len;
        if (((half % 2) + 2) % 2 !== r % 2) half += 1;
        for (let c = 0; c < len && j < grp.tiles.length; c++, j++, k++) {
          const x = left + (half * sx) / 2 + c * sx, y = GROUP_HEAD + r * sy;
          bottom = Math.max(bottom, y + h);
          html += `<div class="hex-wrap" data-i="${k}" style="left:${Math.round(x)}px;top:${y}px;width:${w}px;height:${h}px">
            <div class="hex" style="width:${w}px;height:${h}px"><div class="nm"></div><div class="st"></div>
            ${this.bars ? `<div class="bars" style="width:${w * 0.56}px"><i></i><i></i><i></i></div>` : ""}<div class="big">+</div></div></div>`;
        }
      });
      left += cw + GROUP_GAP;
    });
    const right = left - GROUP_GAP;
    this.inner.style.width = right + "px";
    this.inner.style.height = bottom + "px";
    this.inner.style.left = Math.max(0, Math.round((W - right) / 2)) + "px";
    this.inner.style.top = Math.max(0, Math.round((H - bottom) / 2)) + "px";
    this.inner.innerHTML = html;
    this.finish(w);
  }

  finish(w) {
    this.w = w;
    const fs = w / 104;
    this.nodes = [...this.inner.querySelectorAll(":scope > .hex-wrap")].map((wrap) => {
      const hex = wrap.firstElementChild;
      const n = { wrap, hex, nm: hex.querySelector(".nm"), st: hex.querySelector(".st"), bars: hex.querySelectorAll(".bars i"), big: hex.querySelector(".big") };
      n.nm.style.fontSize = (w < 46 ? Math.max(11, w * 0.34) : 15 * fs) + "px"; n.st.style.fontSize = 10.5 * fs + "px";
      if (w < 20) n.nm.style.display = "none";            // too small for a name: the colour and the tooltip say it
      wrap.addEventListener("mouseenter", () => this.showTip(wrap));
      wrap.addEventListener("mouseleave", () => (this.tip.style.display = "none"));
      wrap.addEventListener("click", () => this.onClick && this.onClick(this.tiles[+wrap.dataset.i]));
      return n;
    });
    this.inner.classList.toggle("small", w < 70);
    this.inner.classList.toggle("tiny", w < 46);   // only the seat number and the colour; the reason is in the tooltip
  }

  update(n, t) {
    n.hex.className = "hex " + t.st;
    n.wrap.classList.toggle("is-plus", t.st === "plus");
    n.nm.textContent = t.st === "plus" ? "" : this.w < 46 ? String(t.name).replace(/^PC-0*/, "") : t.name;
    n.st.textContent = t.label || "";
    n.big.style.display = t.st === "plus" ? "block" : "none";
    if (n.bars.length) {
      n.bars[0].parentElement.style.display = t.st === "plus" ? "none" : "flex";
      [["cpu", "var(--cpu)"], ["gpu", "var(--gpu)"], ["ram", "var(--ram)"]].forEach(([k, c], j) => {
        n.bars[j].style.setProperty("--w", (t[k] ?? 0) + "%"); n.bars[j].style.setProperty("--c", c);
      });
    }
    if (this.tip.style.display !== "none" && this.tipFor === n.wrap) this.fillTip(n.wrap);
  }

  showTip(wrap) {
    if (!this.tooltip) return;
    this.tipFor = wrap;
    this.fillTip(wrap);
    if (!this.tip.innerHTML) return;
    this.tip.style.display = "block";
    const x = wrap.offsetLeft + this.inner.offsetLeft, y = wrap.offsetTop + this.inner.offsetTop;   // rooms or one comb alike
    const tw = this.tip.offsetWidth, th = this.tip.offsetHeight;
    let left = x + this.w + 14; if (left + tw > this.el.clientWidth) left = x - tw - 14;
    let top = y - 10; if (top + th > this.el.clientHeight) top = this.el.clientHeight - th - 4;
    this.tip.style.left = Math.max(4, left) + "px"; this.tip.style.top = Math.max(4, top) + "px";
  }

  fillTip(wrap) { this.tip.innerHTML = this.tooltip(this.tiles[+wrap.dataset.i]) || ""; }
}
