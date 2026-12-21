"""core/history_alert.py - "warmer than usual" from the history (2.0.0, 2026-12-07).

Fixed thresholds (HWiNFO, HWMonitor, our own 85 C warning) only speak when a
part is already hot. A slow drift says more: the GPU running 12 C warmer
than it did two weeks ago AT THE SAME LOAD is dust, a slowing fan, dried
paste or a warmer room, long before any threshold.

Compared per load band, so a gaming evening is never compared with a quiet
desktop week:
    idle    load under 20 %
    medium  20-60 %
    heavy   60 % and more
recent = the last 24 h, usual = the 14 days before that, median of the
5-minute samples (DeepMonitor history). A band needs 6 recent samples
(30 min) and 24 usual ones (2 h) to count.

    drift(db_path=None, now=None) -> {"findings": [...], "compared": [...]}
    message(f, lang) -> one plain sentence with the numbers and the usual causes
Read only, never raises.
"""
from __future__ import annotations

import json
import os
import sqlite3
import time

RECENT_S = 86400
USUAL_DAYS = 14
MIN_RECENT = 6
MIN_USUAL = 24
WARN_DELTA = 8.0       # C warmer than usual at the same load

BANDS = (("idle", 0.0, 20.0), ("medium", 20.0, 60.0), ("heavy", 60.0, 101.0))

# metric -> (load column or None, DeepMonitor row for the graph or None, pl, en)
METRICS = {
    "gpu_temp":    ("gpu_load", "gpu_t_core", "Karta graficzna", "GPU"),
    "cpu_temp":    ("cpu_load", "cpu_t_pkg", "Procesor", "CPU"),
    "mb_temp_vrm": ("cpu_load", None, "Sekcja zasilania (VRM)", "VRM"),
    "mb_temp_sys": (None, None, "Płyta główna", "Motherboard"),
}


def _median(xs):
    xs = sorted(xs)
    n = len(xs)
    if not n:
        return None
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2.0


def _band(load):
    if load is None or load < 0:
        return None
    for name, lo, hi in BANDS:
        if lo <= load < hi:
            return name
    return None


def _ok_temp(v):
    return isinstance(v, (int, float)) and 1.0 <= v <= 125.0


def _rows(path, since):
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(deepmonitor_snapshots)")}
        want = ["ts"] + [c for c in ("cpu_temp", "cpu_load", "gpu_temp", "gpu_load",
                                     "mb_temp_vrm", "mb_temp_sys", "disk_json") if c in cols]
        rows = conn.execute(f"SELECT {', '.join(want)} FROM deepmonitor_snapshots "
                            "WHERE ts >= ? ORDER BY ts", (since,)).fetchall()
    finally:
        conn.close()
    return [dict(zip(want, r)) for r in rows]


def drift(db_path: str | None = None, now: float | None = None) -> dict:
    """findings: parts at least WARN_DELTA warmer than usual at the same load,
    warmest first. compared: every part and band that had enough data."""
    out = {"findings": [], "compared": []}
    if db_path is None:
        try:
            from core.time_travel import _db_path
            db_path = _db_path()
        except Exception:
            db_path = ""
    if not db_path or not os.path.exists(db_path):
        return out
    now = time.time() if now is None else now
    split = now - RECENT_S
    try:
        rows = _rows(db_path, split - USUAL_DAYS * 86400)
    except Exception:
        return out
    # (key, band) -> ([recent], [usual])
    acc: dict = {}
    names: dict = {}
    for r in rows:
        side = 0 if r["ts"] >= split else 1
        for key, (load_col, _iid, _pl, _en) in METRICS.items():
            v = r.get(key)
            if not _ok_temp(v):
                continue
            band = _band(r.get(load_col)) if load_col else "all"
            if band:
                acc.setdefault((key, band), ([], []))[side].append(float(v))
        try:
            disks = json.loads(r.get("disk_json") or "{}") or {}
        except Exception:
            disks = {}
        for mount, d in disks.items():
            t = (d or {}).get("temp")
            if _ok_temp(t):
                key = "disk:" + str(mount)[:2].upper()
                names[key] = str(mount)[:2].upper()
                acc.setdefault((key, "all"), ([], []))[side].append(float(t))
    best: dict = {}
    for (key, band), (rec, usu) in acc.items():
        if len(rec) < MIN_RECENT or len(usu) < MIN_USUAL:
            continue
        mr, mu = _median(rec), _median(usu)
        item = {"key": key, "band": band, "recent": round(mr, 1), "usual": round(mu, 1),
                "delta": round(mr - mu, 1), "n_recent": len(rec), "n_usual": len(usu),
                "iid": METRICS.get(key, (None, None))[1]}
        if key.startswith("disk:"):
            item["drive"] = names.get(key, key[5:])
        out["compared"].append(item)
        if key not in best or item["delta"] > best[key]["delta"]:
            best[key] = item
    out["findings"] = sorted((f for f in best.values() if f["delta"] >= WARN_DELTA),
                             key=lambda f: -f["delta"])
    out["compared"].sort(key=lambda f: -f["delta"])
    return out


def part_name(f: dict, lang: str = "pl") -> str:
    if f["key"].startswith("disk:"):
        return (f"Dysk {f.get('drive')}" if lang == "pl" else f"Drive {f.get('drive')}")
    _l, _i, pl, en = METRICS.get(f["key"], (None, None, f["key"], f["key"]))
    return pl if lang == "pl" else en


def band_text(band: str, lang: str = "pl") -> str:
    pl = {"idle": "w spoczynku", "medium": "przy średnim obciążeniu",
          "heavy": "pod dużym obciążeniem", "all": "średnio"}
    en = {"idle": "at idle", "medium": "at medium load", "heavy": "under heavy load",
          "all": "on average"}
    return (pl if lang == "pl" else en).get(band, band)


_FEMININE = ("gpu_temp", "mb_temp_vrm", "mb_temp_sys")


def message(f: dict, lang: str = "pl") -> str:
    name = part_name(f, lang)
    adj = "cieplejsza" if f["key"] in _FEMININE else "cieplejszy"
    d, rec, usu, band = f["delta"], f["recent"], f["usual"], band_text(f["band"], lang)
    if lang == "pl":
        return (f"{name} od doby jest o {d:.0f} °C {adj} niż zwykle przy podobnym obciążeniu: "
                f"{band} {rec:.0f} °C zamiast {usu:.0f} °C (mediana z 2 tygodni). Najczęściej to kurz, "
                f"wolniej kręcący się wentylator, zaschnięta pasta albo po prostu cieplej w pokoju.")
    return (f"{name} has run {d:.0f} °C warmer than usual at a similar load for the last day: "
            f"{band} {rec:.0f} °C instead of {usu:.0f} °C (median of 2 weeks). Most often it is dust, "
            f"a slower fan, dried paste or simply a warmer room.")


def short(f: dict, lang: str = "pl") -> str:
    """For DeepMonitor's strip: 'GPU: +12 °C niż zwykle pod dużym obciążeniem'."""
    if lang == "pl":
        return f"{part_name(f, lang)}: +{f['delta']:.0f} °C niż zwykle {band_text(f['band'], lang)}"
    return f"{part_name(f, lang)}: +{f['delta']:.0f} °C above usual {band_text(f['band'], lang)}"
