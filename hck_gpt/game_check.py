"""hck_gpt.game_check - "can my PC run X" from the published requirements (2026-12-13).

data/game_requirements.json holds the minimum and recommended hardware that
game makers publish on Steam (a few games sold elsewhere were written in by
hand, marked "hand"). Until now the chat knew 18 games. Offline: the file
ships with the program, nothing is looked up.

    find_game("pojdzie mi helldivers 2?") -> the game's record or None
    gpu_power("NVIDIA GeForce GTX 1060")  -> 100, the scale all cards share
    judge(record, hardware)               -> what passes, and the verdict

The power numbers are a rough 1080p scale used only to compare two cards;
they are never shown.
"""
from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from typing import Dict, List, Optional

# ── one scale for graphics cards, GTX 1060 = 100 ──────────────────────────
# first match wins, so longer names stand before shorter ones
_POWER = [
    ("rtx 5090", 480), ("rtx 5080", 360), ("rtx 5070 ti", 310), ("rtx 5070", 260), ("rtx 5060 ti", 210),
    ("rtx 5060", 180), ("rtx 5050", 135),
    ("rtx 4090", 400), ("rtx 4080", 330), ("rtx 4070 ti", 280), ("rtx 4070", 240), ("rtx 4060 ti", 190),
    ("rtx 4060", 165), ("rtx 4050", 130),
    ("rtx 3090", 300), ("rtx 3080", 270), ("rtx 3070", 210), ("rtx 3060 ti", 185), ("rtx 3060", 155),
    ("rtx 3050 ti", 100), ("rtx 3050", 115), ("rtx 2050", 75),
    ("rtx 2080 ti", 220), ("rtx 2080", 200), ("rtx 2070", 170), ("rtx 2060", 140),
    ("gtx 1660 ti", 128), ("gtx 1660 super", 125), ("gtx 1660", 115), ("gtx 1650 super", 98), ("gtx 1650 ti", 85),
    ("gtx 1650", 75), ("gtx 1630", 48),
    ("gtx 1080 ti", 195), ("gtx 1080", 160), ("gtx 1070 ti", 145), ("gtx 1070", 130), ("gtx 1060", 100),
    ("gtx 1050 ti", 62), ("gtx 1050", 52), ("gt 1030", 28),
    ("gtx 980 ti", 125), ("gtx 980", 102), ("gtx 970", 85), ("gtx 960", 55), ("gtx 950", 46),
    ("gtx 780 ti", 92), ("gtx 780", 76), ("gtx 770", 56), ("gtx 760", 45), ("gtx 750 ti", 36), ("gtx 750", 30),
    ("gtx 690", 85), ("gtx 680", 54), ("gtx 670", 48), ("gtx 660 ti", 41), ("gtx 660", 35), ("gtx 650 ti", 25),
    ("gtx 650", 17), ("gtx 590", 45), ("gtx 580", 35), ("gtx 570", 32), ("gtx 560 ti", 28), ("gtx 560", 25),
    ("gtx 550 ti", 15), ("gtx 480", 29), ("gtx 470", 25), ("gtx 465", 21), ("gtx 460", 20), ("gts 450", 13),
    ("gtx 295", 22), ("gtx 285", 17), ("gtx 280", 16), ("gtx 275", 15), ("gtx 260", 13), ("gts 250", 9),
    ("gt 740", 12), ("gt 730", 8), ("gt 710", 5), ("gt 640", 9), ("gt 630", 5), ("gt 440", 6), ("gt 430", 4),
    ("9800", 8), ("9600", 5), ("8800", 7), ("8600", 2),
    ("mx 150", 27), ("mx150", 27), ("mx250", 30), ("mx330", 32), ("mx350", 38), ("mx450", 50), ("mx550", 58),
    ("rx 9070 xt", 320), ("rx 9070", 290), ("rx 9060 xt", 205), ("rx 9060", 180),
    ("rx 7900", 330), ("rx 7800", 250), ("rx 7700", 220), ("rx 7600", 160), ("rx 7400", 120),
    ("rx 6950", 290), ("rx 6900", 280), ("rx 6800", 250), ("rx 6750", 205), ("rx 6700", 195), ("rx 6650", 160),
    ("rx 6600", 150), ("rx 6500", 75), ("rx 6400", 55), ("rx 5700", 145), ("rx 5600", 125), ("rx 5500", 90),
    ("rx 5300", 70), ("rx 590", 103), ("rx 580", 95), ("rx 570", 85), ("rx 560", 42), ("rx 550", 22),
    ("rx 480", 90), ("rx 470", 78), ("rx 460", 38), ("radeon vii", 165),
    ("vega 64", 145), ("vega 56", 130), ("vega 11", 20), ("vega 10", 18), ("vega 8", 17), ("vega 7", 17),
    ("vega 6", 14), ("vega 3", 8),
    ("r9 fury", 108), ("r9 nano", 98), ("r9 390x", 95), ("r9 390", 88), ("r9 380x", 62), ("r9 380", 57),
    ("r9 295", 130), ("r9 290x", 88), ("r9 290", 80), ("r9 285", 56), ("r9 280x", 60), ("r9 280", 52),
    ("r9 270x", 45), ("r9 270", 40), ("r7 370", 38), ("r7 360", 27), ("r7 265", 35), ("r7 260x", 25), ("r7 260", 22),
    ("r7 250x", 18), ("r7 250", 12), ("r7 240", 8), ("r5 240", 5), ("r5 230", 3),
    ("hd 7990", 95), ("hd 7970", 58), ("hd 7950", 50), ("hd 7870", 43), ("hd 7850", 35), ("hd 7790", 26),
    ("hd 7770", 20), ("hd 7750", 16), ("hd 6990", 48), ("hd 6970", 32), ("hd 6950", 28), ("hd 6870", 25),
    ("hd 6850", 20), ("hd 6790", 17), ("hd 6770", 14), ("hd 6750", 12), ("hd 6670", 9), ("hd 6570", 6),
    ("hd 5870", 25), ("hd 5850", 21), ("hd 5770", 14), ("hd 5750", 12), ("hd 5670", 8), ("hd 5570", 5),
    ("hd 4890", 14), ("hd 4870", 12), ("hd 4850", 10), ("hd 4830", 8), ("hd 4770", 9), ("hd 4670", 5),
    ("hd 4650", 4), ("hd 3870", 6), ("hd 3850", 5),
    ("arc b580", 170), ("arc b570", 150), ("arc a770", 160), ("arc a750", 145), ("arc a580", 138),
    ("arc a380", 60), ("arc a310", 35), ("arc a370", 45), ("arc a350", 35), ("arc a550", 90), ("arc a730", 130),
    ("arc 140v", 58), ("arc 130v", 52), ("arc 140t", 58), ("arc 130t", 52),
    # built into the processor
    ("890m", 62), ("880m", 55), ("780m", 50), ("760m", 40), ("740m", 28), ("680m", 42), ("660m", 28), ("610m", 8),
    ("iris xe", 22), ("iris pro", 10), ("iris plus", 12), ("iris", 10),
    ("uhd graphics 770", 12), ("uhd 770", 12), ("uhd graphics 730", 10), ("uhd 730", 10), ("uhd 710", 6),
    ("uhd 630", 8), ("uhd 620", 7), ("uhd 610", 5), ("uhd 600", 3), ("uhd", 8),
    ("hd graphics 6000", 7), ("hd graphics 5500", 5), ("hd graphics 5000", 6), ("hd graphics 4600", 6),
    ("hd graphics 4400", 5), ("hd graphics 4000", 4), ("hd graphics 3000", 2), ("hd graphics 2500", 2),
    ("hd graphics 530", 7), ("hd graphics 520", 6), ("hd graphics 630", 8), ("hd graphics 620", 7), ("hd graphics 610", 5),
    ("hd graphics 500", 3), ("hd 4600", 6), ("hd 4400", 5), ("hd 4000", 4), ("hd 3000", 2), ("hd 2000", 1),
    ("hd 5500", 5), ("hd 520", 6), ("hd 530", 7), ("hd 620", 7), ("hd 630", 8), ("hd 5000", 6), ("hd 6000", 7),
    ("intel graphics 4000", 4), ("arc graphics", 45), ("radeon graphics", 17), ("intel hd graphics", 4), ("intel graphics", 8),
]
_INTEGRATED = re.compile(r"\b(uhd|iris|hd graphics|intel graphics|arc graphics|radeon graphics|vega (?:3|6|7|8|10|11)|\d{3}m|"
                         r"hd (?:2000|2500|3000|4000|4400|4600|5000|5500|6000|520|530|610|620|630)|arc 1[34]0[vt])\b")


def _plain(text: str) -> str:
    s = (text or "").lower().replace("®", " ").replace("™", " ")
    s = re.sub(r"\((?:r|tm)\)", " ", s)
    s = re.sub(r"[-_/,;|+]", " ", s)
    # "gtx1060", "rtx3060ti", "hd7850" -> "gtx 1060", "rtx 3060 ti", "hd 7850"
    s = re.sub(r"\b(rtx|gtx|gts|gt|rx|hd|uhd|r[579]|vega|arc)\s*([ab]?\d{2,4})", r"\1 \2", s)
    s = re.sub(r"(\d{3,4})\s?(ti|super|xtx|xt|gre)\b", r"\1 \2", s)
    s = re.sub(r"\b(?:geforce|nvidia) (?=1\d{3}\b|[5-9]\d{2}\b)", "gtx ", s)
    s = re.sub(r"\b(?:geforce|nvidia) (?=[2-5]0\d0\b)", "rtx ", s)
    return re.sub(r"\s+", " ", s).strip()


def gpu_powers(text: str) -> List[tuple]:
    """[(name, power)] of every graphics card named in the text."""
    s = " " + _plain(text) + " "
    out, taken = [], []
    for key, p in _POWER:
        for m in re.finditer(r"(?<![a-z0-9])" + re.escape(key) + r"(?![0-9])(?!x\b)", s):
            if any(a < m.end() and m.start() < b for a, b in taken):
                continue
            taken.append(m.span())
            out.append((m.start(), key, p))
    return [(k, p) for _pos, k, p in sorted(out)]


def gpu_power(name: str) -> int:
    """Power of one card; laptop chips run lower than the desktop card."""
    got = gpu_powers(name)
    if got:
        p = got[0][1]
        if re.search(r"\b(laptop|mobile|max q|notebook)\b", _plain(name)) and got[0][0].startswith("rtx"):
            p = round(p * (0.7 if re.search(r"rtx [345]0[789]0", got[0][0]) else 0.88))
        return p
    try:
        from core import hardware_compat as hc
        rec = hc.identify_gpu(name)
        return round(rec["perf"] * 8) if rec and rec.get("perf") else 0
    except Exception:
        return 0


def is_integrated(name: str) -> bool:
    return bool(_INTEGRATED.search(_plain(name)))


# ── processors: a coarse class, only to say "clearly too slow" ────────────
def cpu_class(text: str) -> float:
    """0 when unknown. Uses the parts library, else generation and family."""
    try:
        from core import hardware_compat as hc
        rec = hc.identify_cpu(text)
        if rec:
            return hc._cpu_class(rec)
    except Exception:
        pass
    s = _plain(text)
    m = re.search(r"\bi([3579]) ?(\d{3,5})([a-z]*)\b", s)
    if m:
        tier, num, suf = int(m.group(1)), m.group(2), m.group(3)
        gen = 1 if len(num) == 3 else int(num[:-3])
        base = {1: 5, 2: 6, 3: 8, 4: 10, 5: 11, 6: 13, 7: 15, 8: 20, 9: 23, 10: 27, 11: 33, 12: 45, 13: 52, 14: 54}.get(gen, 30)
        b = base + {3: 1.2, 5: 1.8, 7: 2.5, 9: 4}[tier]
        return b * (0.75 if "u" in suf or "g" in suf else 1)
    m = re.search(r"\b(?:ryzen|r) ?([3579]) ?(\d{4})([a-z]*)\b", s)
    if m:
        base = {1: 16, 2: 19, 3: 28, 4: 30, 5: 38, 6: 42, 7: 48, 8: 50, 9: 58}.get(int(m.group(2)[0]), 30)
        return (base + {3: 2, 5: 3, 7: 5, 9: 7}[int(m.group(1))]) * (0.75 if "u" in m.group(3) else 1)
    return 0.0


def cpu_classes(text: str) -> List[float]:
    parts = re.split(r"\b(?:or|and|lub|equivalent|oder)\b|[/,;|]", (text or "").lower())
    return [c for c in (cpu_class(p) for p in parts) if c]


# ── which game ────────────────────────────────────────────────────────────
_ROMAN = {"ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8", "xiv": "14", "xv": "15", "xvi": "16"}
_FOLD = str.maketrans("ąćęłńóśźżöüéèêàáíúñç", "acelnoszzoueeeaaiunc")


def fold_name(text: str) -> str:
    """Lower case, letters and digits only, roman numerals as digits."""
    s = re.sub(r"[®™©]", "", (text or "").lower()).translate(_FOLD)
    s = re.sub(r"['’`]", "", s)
    words = re.sub(r"[^a-z0-9]+", " ", s).split()
    return " ".join(_ROMAN.get(w, w) if i else w for i, w in enumerate(words))


def _path() -> Optional[str]:
    try:
        from utils.paths import APP_DIR, BUNDLE_DIR
        bases = [BUNDLE_DIR, APP_DIR]
    except Exception:
        bases = []
    bases.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for b in bases:
        p = os.path.join(b, "data", "game_requirements.json")
        if os.path.exists(p):
            return p
    return None


@lru_cache(maxsize=1)
def _names() -> Dict[str, dict]:
    """{folded name or short name: record}."""
    try:
        with open(_path(), encoding="utf-8") as f:
            games = json.load(f)["games"]
    except Exception:
        return {}
    for g in games:                   # store texts ("Intel Core i3 – 10100") with a plain hyphen (27.12)
        for side in ("min", "rec"):
            req = g.get(side)
            if isinstance(req, dict):
                for k, v in req.items():
                    if isinstance(v, str):
                        req[k] = v.replace("\u2013", "-").replace("\u2014", "-")
    out: Dict[str, dict] = {}
    for g in games:
        for n in g.get("aka", []):
            out[fold_name(n)] = g
    for g in games:
        out.setdefault(fold_name(g["name"]), g)
    return out


def all_games() -> List[dict]:
    seen, out = set(), []
    for g in _names().values():
        if id(g) not in seen:
            seen.add(id(g))
            out.append(g)
    return out


# one-word names that are also ordinary words: only right after a "run" verb
# or when the question is already about a game
_COMMON = frozenset("""rust raft control stray portal inside dusk marathon fable hood crack peak squad cairn hunger nocturne
    exodus palia firework perspective capote long forest escape poco once human big walk bodycam icarus air duet grounded
    content warning warning flowers calm ib horses wardogs hades spore aniimo""".split())


def find_game(text: str, sure: bool = False) -> Optional[dict]:
    """The longest known game name in the text. sure=True refuses names that
    are ordinary words (for routing, before the topic is known)."""
    t = " " + fold_name(text) + " "
    best, size = None, 0
    for n, g in _names().items():
        if len(n) <= size or f" {n} " not in t:
            # Polish endings: "cyberpunka", "wiedzmina", "elden ringa"
            if len(n) <= size or len(n) < 6 or not re.search(rf" {re.escape(n)}(?:a|u|em|ie|owi)? ", t):
                continue
        if sure and n in _COMMON:
            continue
        # "Half-Life 3" is not Half-Life 2, "Mafia 4" is not Mafia
        if re.search(rf" {re.escape(n)}(?:a|u|em|ie|owi)? (?:[2-9]|1[0-9])(?! ?(?:k|fps|hz|gb|x)\b) ", t):
            continue
        best, size = g, len(n)
    return best


_RX_RUN = re.compile(
    r"\b(pojdzie|pojda|odpal\w*|uciagn\w*|pociagn\w*|udzwign\w*|ruszy|zagram|pogram|wystarczy (?:na|do)|da rade|dam rade|uruchomie|uruchomi)\b"
    r"|\b(can|could|will|would|does|do) (i|my \w+|this \w+|it) (run|play|handle|support)\b|\b(run|runs|play|playable) .{0,30}\b(on|with) (my|this|a|an)\b"
    r"|\bwill .{2,40} run\b|\brequirements?\b|\bwymagani\w*|\bspecs? (for|to run|do)\b|\bwhat do i need (for|to play)\b|\b(good|strong|fast) enough (for|to)\b|\benough (for|to (run|play))\b|\bwystarczy\b"
    r"|\b(ile|jakie|how many) (fps|klatek)\w* (bede|moge|dostane|wyciagn\w*|bedzie|will|can|would|should)\b|\b(ile|jakie|how many) (fps|klatek)\w* .*\b(rtx|gtx|rx) ?\d{3,4}")
_RX_NOT_RUN = re.compile(r"\b(why|dlaczego|czemu|slow\w*|wolno|crash\w*|wywala|zacina|tnie|lag\w*|stutter\w*|nie (?:odpala|uruchamia|wlacza|dziala)|"
                         r"won t|doesn t|stopped|tpm|secure boot|anti ?cheat|vanguard|linux)\b")


def asks_if_runs(text: str) -> bool:
    """"pojdzie mi X", "can I run X", "X requirements", X being a known game."""
    t = fold_name(text)
    m = _RX_RUN.search(t)
    if not m or _RX_NOT_RUN.search(t):
        return False
    if find_game(t, sure=True):
        return True
    g = find_game(t)                    # "Rust", "Control": the name has to stand by the verb
    return bool(g and re.search(rf"\b(run|play|handle|for|w|na|do|mi|pojdzie|odpale|uruchomie|uciagne|wymagania) {re.escape(fold_name(g['name']))}\b", t))


# ── the comparison ────────────────────────────────────────────────────────
def _from_vram(v: float) -> int:
    """"a card with 1 GB": roughly what such a card could do in its day."""
    for limit, p in ((0.3, 3), (0.6, 5), (1.1, 12), (2.1, 30), (3.1, 45), (4.1, 62), (6.1, 100), (8.1, 150)):
        if v <= limit:
            return p
    return 200


def judge(game: dict, ram_gb: Optional[float], gpu_name: str, vram_gb: Optional[float],
          cpu_name: str = "") -> dict:
    """{"ram", "gpu", "cpu": "rec" | "min" | "low" | None, "verdict":
    "rec" | "min" | "low" | "unknown", "weak": the part that decides,
    "near": the card is close to the recommended one}."""
    lo, hi = game.get("min") or {}, game.get("rec") or {}
    out = {"ram": None, "gpu": None, "cpu": None}

    # Windows reports a little less than the sticks hold: 8 GB shows as 7.85
    if ram_gb and (lo.get("ram") or hi.get("ram")):
        need, good = lo.get("ram") or 0, hi.get("ram") or lo.get("ram") or 0
        out["ram"] = "low" if ram_gb < need * 0.9 else "rec" if ram_gb >= good * 0.9 else "min"

    mine = gpu_power(gpu_name)
    need = [lo["power"]] if lo.get("power") else [p for _n, p in gpu_powers(lo.get("gpu", ""))]
    good = [p for _n, p in gpu_powers(hi.get("gpu", ""))]
    if not need and lo.get("vram"):
        need = [_from_vram(lo["vram"])]
    if not good and hi.get("vram"):
        good = [_from_vram(hi["vram"])]
    if mine and (need or good):
        # makers name one card per brand: the weaker of them is enough
        n, g = (min(need) if need else 0), (min(good) if good else 0)
        out["gpu"] = "low" if n and mine < n * 0.9 else "rec" if g and mine >= g * 0.93 else "min"
        if not n and g and mine < g * 0.4:
            out["gpu"] = "low"
        if not g:                              # only a minimum was published
            out["gpu"] = "rec" if mine >= n * 1.8 else out["gpu"]
    elif vram_gb and (lo.get("vram") or hi.get("vram")):
        n, g = lo.get("vram") or 0, hi.get("vram") or 0
        out["gpu"] = "low" if vram_gb < n * 0.9 else "rec" if g and vram_gb >= g * 0.9 else "min"
    elif mine and game.get("min"):             # no card named at all: a light game
        out["gpu"] = "rec" if mine >= 30 else "min"

    c = cpu_class(cpu_name)
    cn, cg = cpu_classes(lo.get("cpu", "")), cpu_classes(hi.get("cpu", ""))
    if c and (cn or cg):
        n, g = (min(cn) if cn else 0), (min(cg) if cg else 0)
        out["cpu"] = "low" if n and c < n * 0.75 else "rec" if g and c >= g * 0.85 else "min"
        if not g:
            out["cpu"] = "rec" if c >= n * 1.5 else out["cpu"]

    rank = {"low": 0, "min": 1, "rec": 2}
    # the processor class is too rough to decide: it gets a line of its own
    known = {k: rank[out[k]] for k in ("gpu", "ram") if out[k]}
    if not known:
        return {**out, "verdict": "unknown", "weak": None, "near": False}
    weak = min(known, key=lambda k: (known[k], ("gpu", "ram").index(k)))
    near = bool(mine and good and mine >= min(good) * 0.72)
    if out["gpu"] is None and known[weak] > 0:
        return {**out, "verdict": "unknown", "weak": None, "near": False}
    return {**out, "verdict": ("low", "min", "rec")[known[weak]], "weak": weak, "near": near}
