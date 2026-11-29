"""
Frame stats  -  PC Workman
==========================
1% and 0.1% low FPS (2026-11-21), for the in-game overlay and the hck_GPT
summary at the end of a game session.

Average FPS hides stutter: 120 FPS on average with a 40 ms hitch every few
seconds feels bad. "1% low" is the frame rate of the slowest 1% of frames
(1000 / the average of the longest 1% frame times), "0.1% low" of the
slowest 0.1%. Same definition as CapFrameX and most reviews.

Frame times come from RivaTuner Statistics Server, like the FPS itself
(core/fps_monitor.py): its shared memory carries the last frame's time
(dwFrameTime, microseconds) and a frame counter. A background thread reads
them every POLL_S while a game runs and keeps a frame time each time the
counter moves. At very high frame rates (over ~100 FPS) some frames fall
between two reads; the lows are then a close estimate, and the summary
says how many frames it is based on. Without RTSS there is nothing to read
and nothing is shown.
"""
from __future__ import annotations

import struct
import sys
import threading
import time
from collections import deque

POLL_S = 0.01
KEEP = 200_000
LIVE_WINDOW_S = 60.0
MIN_FRAMES_1 = 100
MIN_FRAMES_01 = 1000

_E_PID, _E_TIME0, _E_FRAMES, _E_FRAMETIME = 0, 268, 276, 280


def lows(frame_ms) -> dict:
    """{"frames", "avg_fps", "low1", "low01"} from frame times in ms.
    low01 is None under MIN_FRAMES_01 frames; everything None under
    MIN_FRAMES_1."""
    ft = [f for f in frame_ms if 0 < f < 5000]
    n = len(ft)
    out = {"frames": n, "avg_fps": None, "low1": None, "low01": None}
    if n < MIN_FRAMES_1:
        return out
    out["avg_fps"] = round(1000.0 * n / sum(ft), 1)
    srt = sorted(ft, reverse=True)
    k1 = max(1, n // 100)
    out["low1"] = round(1000.0 / (sum(srt[:k1]) / k1), 1)
    if n >= MIN_FRAMES_01:
        k01 = max(1, n // 1000)
        out["low01"] = round(1000.0 / (sum(srt[:k01]) / k01), 1)
    return out


class FrameSampler:
    def __init__(self):
        self._lock = threading.Lock()
        self._frames: deque = deque(maxlen=KEEP)     # (ts, ms)
        self._thread = None
        self._stop = threading.Event()
        self._since = 0.0

    # ── RTSS ──────────────────────────────────────────────────────────────────
    @staticmethod
    def _open():
        """(mmap, entry offsets list) or (None, None)."""
        if not sys.platform.startswith("win"):
            return None, None
        import mmap
        try:
            mm = mmap.mmap(-1, 24, "RTSSSharedMemoryV2", access=mmap.ACCESS_READ)
            hdr = mm.read(24)
            mm.close()
        except Exception:
            return None, None
        if hdr[:4] != b"RTSS":
            return None, None
        esize, aoff, asize = struct.unpack_from("<III", hdr, 8)
        if esize < 284 or not 0 < asize <= 4096:
            return None, None
        total = aoff + asize * esize
        try:
            mm = mmap.mmap(-1, total, "RTSSSharedMemoryV2", access=mmap.ACCESS_READ)
        except Exception:
            return None, None
        return mm, [aoff + i * esize for i in range(asize)]

    @staticmethod
    def _pick(mm, bases, pid):
        """Entry offset of the game: the foreground pid, else the busiest."""
        best, best_frames = None, -1
        for b in bases:
            p, = struct.unpack_from("<I", mm, b + _E_PID)
            if not p:
                continue
            if pid and p == pid:
                return b
            fr, = struct.unpack_from("<I", mm, b + _E_FRAMES)
            if fr > best_frames:
                best, best_frames = b, fr
        return best

    def _run(self):
        mm, bases, base, last_pick = None, None, None, 0.0
        last_key = None
        while not self._stop.is_set():
            now = time.time()
            if mm is None:
                mm, bases = self._open()
                if mm is None:
                    self._stop.wait(2.0)
                    continue
            try:
                if base is None or now - last_pick > 2.0:
                    try:
                        from utils.win_active import foreground_pid
                        pid = foreground_pid()
                    except Exception:
                        pid = 0
                    base = self._pick(mm, bases, pid)
                    last_pick = now
                if base is not None:
                    t0, = struct.unpack_from("<I", mm, base + _E_TIME0)
                    fr, ft = struct.unpack_from("<II", mm, base + _E_FRAMES)
                    key = (t0, fr)
                    if key != last_key and fr > 0 and ft > 0:
                        if last_key is not None:
                            with self._lock:
                                self._frames.append((now, ft / 1000.0))
                        last_key = key
            except Exception:
                try:
                    mm.close()
                except Exception:
                    pass
                mm, base = None, None
            self._stop.wait(POLL_S)
        if mm is not None:
            try:
                mm.close()
            except Exception:
                pass

    # ── control ───────────────────────────────────────────────────────────────
    def start(self) -> None:
        with self._lock:
            self._frames.clear()
            self._since = time.time()
        self._stop.clear()          # a thread still winding down keeps running
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, daemon=True, name="frame_stats")
        self._thread.start()

    def stop(self) -> dict:
        """Stop and return the whole session's lows."""
        self._stop.set()
        res = self.session()
        return res

    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive() and not self._stop.is_set())

    def add(self, ms: float, ts: float | None = None) -> None:
        """For tests and other sources of frame times."""
        with self._lock:
            self._frames.append((time.time() if ts is None else ts, float(ms)))

    def live(self, window_s: float = LIVE_WINDOW_S) -> dict:
        cut = time.time() - window_s
        with self._lock:
            ft = [ms for ts, ms in self._frames if ts >= cut]
        return lows(ft)

    def session(self) -> dict:
        with self._lock:
            ft = [ms for _ts, ms in self._frames]
        return lows(ft)


frame_sampler = FrameSampler()
