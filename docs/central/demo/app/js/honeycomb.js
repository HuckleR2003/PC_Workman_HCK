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
  let best = { rows: [n], w: 20 };
  for (let maxLen = 3; maxLen <= 16; maxLen++) {
    const rows = rowsFor(n, maxLen);
    const longest = Math.max(...rows);
    const wByWidth = (width - gap * (longest - 1) - 8) / (longest + 0.5);
    const hUnits = (rows.length - 1) * 0.75 + 1; // in hex heights
    const wByHeight = (height - gap * 0.87 * (rows.length - 1) - 8) / (hUnits * HEX_RATIO);
    const w = Math.min(wByWidth, wByHeight, maxW);
    if (w > best.w) best = { rows, w: Math.floor(w) };
  }
  return best;
}

export class Honeycomb {
  constructor(el, { onClick, tooltip, gap = 7, maxW = 128, bars = true } = {}) {
    this.el = el; this.onClick = onClick; this.tooltip = tooltip; this.gap = gap; this.maxW = maxW; this.bars = bars;
    this.key = ""; this.tiles = [];
    this.inner = document.createElement("div");
    this.inner.className = "honey";
    this.tip = document.createElement("div");
    this.tip.className = "tip"; this.tip.style.display = "none";
    el.append(this.inner, this.tip);
    // Only a new width needs a new layout; the height follows from it. Drawing in the next frame keeps
    // the observer out of a loop when the new layout changes the height.
    this.roW = 0;
    this.ro = new ResizeObserver((entries) => {
      const w = Math.round(entries[0].contentRect.width);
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
    this.w = w;
    const fs = w / 104;
    this.nodes = [...this.inner.children].map((wrap) => {
      const hex = wrap.firstElementChild;
      const n = { wrap, hex, nm: hex.querySelector(".nm"), st: hex.querySelector(".st"), bars: hex.querySelectorAll(".bars i"), big: hex.querySelector(".big") };
      n.nm.style.fontSize = 15 * fs + "px"; n.st.style.fontSize = 10.5 * fs + "px";
      wrap.addEventListener("mouseenter", () => this.showTip(wrap));
      wrap.addEventListener("mouseleave", () => (this.tip.style.display = "none"));
      wrap.addEventListener("click", () => this.onClick && this.onClick(this.tiles[+wrap.dataset.i]));
      return n;
    });
    if (w < 70) this.inner.classList.add("small"); else this.inner.classList.remove("small");
  }

  update(n, t) {
    n.hex.className = "hex " + t.st;
    n.wrap.classList.toggle("is-plus", t.st === "plus");
    n.nm.textContent = t.st === "plus" ? "" : t.name;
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
    const x = wrap.offsetLeft + this.inner.offsetLeft, y = wrap.offsetTop + this.inner.offsetTop;
    const tw = this.tip.offsetWidth, th = this.tip.offsetHeight;
    let left = x + this.w + 14; if (left + tw > this.el.clientWidth) left = x - tw - 14;
    let top = y - 10; if (top + th > this.el.clientHeight) top = this.el.clientHeight - th - 4;
    this.tip.style.left = Math.max(4, left) + "px"; this.tip.style.top = Math.max(4, top) + "px";
  }

  fillTip(wrap) { this.tip.innerHTML = this.tooltip(this.tiles[+wrap.dataset.i]) || ""; }
}
