// The welcome window's 2.5D scene: an isometric monitor with a live honeycomb,
// cables to PC towers and a small browser with fleet notes. Pure SVG + CSS.
import { t } from "./i18n.js";

const FILL = { ok: "#22c55e", warn: "#f5b400", crit: "#ef4444", grey: "#4a5068" };

export function mountScene(svg, browser, { mode, pcs }) {
  // mode: "none" (no licence), "live", "hub" (after sign-in: a small surprise)
  const live = mode !== "none";
  const OX = 320, OY = 362, C = 0.866;
  const P = (x, y, z) => [OX + (x - y) * C, OY + (x + y) * 0.5 - z];
  const pts = (a) => a.map((p) => P(...p).map((n) => n.toFixed(1)).join(",")).join(" ");
  const box = (x, y, z, w, d, h, top, left, right) =>
    `<polygon points="${pts([[x, y + d, z], [x + w, y + d, z], [x + w, y + d, z + h], [x, y + d, z + h]])}" fill="${left}"/>
     <polygon points="${pts([[x + w, y, z], [x + w, y + d, z], [x + w, y + d, z + h], [x + w, y, z + h]])}" fill="${right}"/>
     <polygon points="${pts([[x, y, z + h], [x + w, y, z + h], [x + w, y + d, z + h], [x, y + d, z + h]])}" fill="${top}"/>`;

  let s = `<defs><linearGradient id="scr" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#151832"/><stop offset="1" stop-color="#0a0c18"/></linearGradient>
    <radialGradient id="glow" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#7c3aed" stop-opacity=".45"/><stop offset="1" stop-color="#7c3aed" stop-opacity="0"/></radialGradient></defs>`;
  const g0 = P(130, 90, 0);
  s += `<ellipse cx="${g0[0]}" cy="${g0[1]}" rx="380" ry="200" fill="url(#glow)"/>`;
  s += `<polygon points="${pts([[-170, -110, 0], [430, -110, 0], [430, 290, 0], [-170, 290, 0]])}" fill="rgba(124,58,237,.06)" stroke="rgba(167,139,250,.18)"/>`;
  for (let g = -110; g <= 290; g += 50) s += `<polyline points="${pts([[-170, g, 0], [430, g, 0]])}" stroke="rgba(167,139,250,.07)" fill="none"/>`;
  for (let g = -170; g <= 430; g += 50) s += `<polyline points="${pts([[g, -110, 0], [g, 290, 0]])}" stroke="rgba(167,139,250,.07)" fill="none"/>`;

  const towers = [[-130, 130], [10, 200], [170, 200], [330, 130]];
  towers.forEach(([tx, ty], i) => {
    const a = P(150, 10, 2), b = P(tx + 24, ty, 18), m = P((150 + tx) / 2, (10 + ty) / 2 + 40, 0);
    const d = `M${a[0]},${a[1]} Q${m[0]},${m[1]} ${b[0]},${b[1]}`;
    s += `<path class="cable" d="${d}" stroke="rgba(167,139,250,.28)"/>`;
    if (live) s += `<path class="cable f" d="${d}" stroke="#c4b5fd" style="animation-delay:${i * 0.3}s"/>`;
  });
  s += box(95, -30, 0, 110, 70, 7, "#2a2e48", "#1b1e33", "#14172a");
  s += box(138, 0, 7, 24, 12, 78, "#30345a", "#23264a", "#191c36");
  const MZ = 85, MW = 300, MD = 16, MH = 190;
  s += box(0, 0, MZ, MW, MD, MH, "#3a3f66", "#1f2340", "#2a2e52");
  const s0 = P(10, MD, MZ + MH - 10);
  s += `<g transform="matrix(${C},0.5,0,1,${s0[0].toFixed(1)},${s0[1].toFixed(1)})">
    <rect width="${MW - 20}" height="${MH - 20}" rx="4" fill="url(#scr)"/>
    <rect width="${MW - 20}" height="14" fill="#1b1f3b"/><circle cx="8" cy="7" r="2.4" fill="#a78bfa"/><rect x="16" y="5" width="60" height="4" rx="2" fill="#3b4070"/>
    <rect x="${MW - 70}" y="4" width="46" height="6" rx="3" fill="${live ? "#34d399" : "#f5b400"}" opacity=".85"/><g class="scrhex"></g></g>`;
  s += `<polygon points="${pts([[10, MD, MZ + MH - 10], [150, MD, MZ + MH - 10], [80, MD, MZ + 10], [10, MD, MZ + 10]])}" fill="rgba(255,255,255,.025)"/>`;
  const led = ["#22c55e", "#f5b400", "#22c55e", "#ef4444"];
  towers.forEach(([tx, ty], i) => {
    s += box(tx, ty, 0, 48, 74, 96, "#2c3052", "#1c1f38", "#242848");
    s += `<polygon points="${pts([[tx + 6, ty + 74, 88], [tx + 42, ty + 74, 88], [tx + 42, ty + 74, 84], [tx + 6, ty + 74, 84]])}" fill="#3b4070"/>`;
    const l = P(tx + 12, ty + 74, 72);
    s += `<circle class="led" cx="${l[0]}" cy="${l[1]}" r="3.2" fill="${live ? led[i] : "#4a5068"}"/>`;
    for (let v = 0; v < 4; v++) s += `<polyline points="${pts([[tx + 10, ty + 74, 50 - v * 9], [tx + 38, ty + 74, 50 - v * 9]])}" stroke="#14172a" stroke-width="2.2"/>`;
  });
  if (mode === "hub") {
    const c0 = P(150, 16, MZ + MH / 2);
    s += `<ellipse cx="${c0[0]}" cy="${c0[1]}" rx="230" ry="190" fill="none" stroke="#a78bfa" stroke-opacity=".22" stroke-width="2" stroke-dasharray="2 10" class="spin"/>`;
    s += `<ellipse cx="${c0[0]}" cy="${c0[1]}" rx="270" ry="225" fill="none" stroke="#34d399" stroke-opacity=".12" stroke-width="1.5"/>`;
    [[-120, -40, "#c4b5fd", 9], [-90, 150, "#34d399", 6], [210, -120, "#fde68a", 7], [250, 60, "#c4b5fd", 11], [-40, -170, "#34d399", 5], [150, 170, "#fff", 5], [330, -40, "#c4b5fd", 6]].forEach(([dx, dy, col, r], i) => {
      const x = c0[0] + dx, y = c0[1] + dy;
      s += `<path class="float" style="animation-delay:${i * 0.4}s" d="M${x},${y - r} Q${x},${y} ${x + r},${y} Q${x},${y} ${x},${y + r} Q${x},${y} ${x - r},${y} Q${x},${y} ${x},${y - r}Z" fill="${col}" opacity=".9"/>`;
    });
  }
  const label = live ? t("badgeLive", { n: pcs }) : t("badgeNone");
  const bw = Math.round(label.length * 8.1 + 58), bp = P(150, 8, MZ + MH + 52), col = live ? "#34d399" : "#f5b400";
  s += `<g class="float"><g transform="translate(${bp[0] - bw / 2},${bp[1] - 20})">
    <rect width="${bw}" height="38" rx="19" fill="${live ? "#0f1f1a" : "#211a08"}" stroke="${col}" stroke-opacity=".55"/>
    <circle cx="22" cy="19" r="5" fill="${col}"/><circle cx="22" cy="19" r="10" fill="${col}" opacity=".18"/>
    <text x="38" y="24" font-family="InterC" font-size="13" font-weight="700" fill="${live ? "#a7f3d0" : "#fde68a"}">${label}</text></g></g>`;
  svg.innerHTML = s;

  // honeycomb on the monitor screen
  const SH = svg.querySelector(".scrhex");
  const hw = 30, hh = 34.6, sx = hw + 3, sy = hh * 0.75 + 3;
  const base = ["ok", "ok", "ok", "warn", "ok", "ok", "crit", "ok", "ok", "ok", "ok", "ok", "warn", "ok", "ok", "ok", "ok", "ok", "ok", "grey", "ok", "ok", "ok", "ok", "ok", "ok", "ok", "ok", "ok", "ok"];
  const hexPath = (cx, cy) => { const w = hw / 2, h = hh / 2; return `M${cx},${cy - h} L${cx + w},${cy - h / 2} L${cx + w},${cy + h / 2} L${cx},${cy + h} L${cx - w},${cy + h / 2} L${cx - w},${cy - h / 2}Z`; };
  let k = 0, sh = "";
  [7, 8, 7, 8].forEach((n, r) => {
    const off = ((8 - n) * sx) / 2;
    for (let c = 0; c < n; c++, k++) {
      const st = mode === "hub" ? (k === 12 ? "warn" : "ok") : live ? base[k] : k % 5 === 0 ? "grey" : base[k];
      sh += `<path class="shex" d="${hexPath(16 + off + c * sx + hw / 2, 34 + r * sy)}" fill="${FILL[st]}" opacity="${live ? 0.95 : 0.5}"/>`;
    }
  });
  SH.innerHTML = sh;

  // the small browser window
  const yl = t("bY"), gl = t("bG");
  browser.innerHTML = `<div class="bar"><i></i><i></i><i></i><div class="u"><span style="color:${live ? "#34d399" : "#f5b400"}">●</span>${location.host}</div></div>
    <div class="in"><div class="mh"></div><div class="info"><div class="ln y">${yl[0].replace("{pc}", "PC-08")}</div><div class="ln g out"></div><div class="sub">${t("bSub")}</div></div></div>`;
  const MH_ = browser.querySelector(".mh");
  MH_.innerHTML = [[0, 0], [33, 0], [66, 0], [16.5, 29], [49.5, 29], [82.5, 29], [33, 58]]
    .map(([x, y], i) => `<b style="left:${x}px;top:${y}px;background:${FILL[["ok", "warn", "ok", "ok", "crit", "ok", "ok"][i]]}"></b>`).join("");

  // animation: tiles change colours; the yellow note fades out, a green one replaces it, then a new yellow
  const pcsList = ["PC-08", "PC-04", "PC-29"];
  let tick = 0;
  const timer = setInterval(() => {
    tick++;
    const paths = SH.querySelectorAll(".shex");
    if (live) for (let j = 0; j < 3; j++) {
      const p = paths[(tick * 7 + j * 11) % paths.length]; const r = (tick + j) % 9;
      p.setAttribute("fill", FILL[mode === "hub" ? (r === 0 ? "warn" : "ok") : r === 0 ? "crit" : r < 3 ? "warn" : "ok"]);
    }
    const bs = MH_.querySelectorAll("b"); bs[(tick * 3) % bs.length].style.background = FILL[tick % 4 === 0 ? "warn" : "ok"];
    const ly = browser.querySelector(".ln.y"), lg = browser.querySelector(".ln.g"), n = Math.floor(tick / 2) % 3;
    if (tick % 2 === 1) { ly.classList.add("out"); lg.textContent = gl[n].replace("{pc}", pcsList[n]); lg.classList.remove("out"); }
    else { lg.classList.add("out"); ly.textContent = yl[n].replace("{pc}", pcsList[n]); ly.classList.remove("out"); }
  }, 1400);
  return () => clearInterval(timer);
}
