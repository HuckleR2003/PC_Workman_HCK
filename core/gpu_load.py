"""core/gpu_load.py - a 3D scene that keeps the graphics card busy (2.0.0, 2026-12-19).

The graphics part of the Benchmark. A fractal is drawn with OpenGL, which comes
with every graphics driver, so nothing has to be installed. Every pixel costs
the same number of steps whatever the picture shows, so the frames per second
say how fast the card is and not where the camera looks.

It runs in a process of its own (startup.py --gpu-scene ...): a driver that
fails takes this process with it, not PC Workman. The process writes what it
does to a small file and ends by itself after the time it was given, when
PC Workman disappears, or when it is told to.

The work goes out in slices of about 10 ms with two of them waiting in line.
Windows resets a driver that does not answer for two seconds; this stays two
hundred times below, and the desktop keeps moving.

    Scene(seconds).start() .state() .stop()      used by core/benchmark.py
    main(argv)                                   the process itself
"""
from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import time

FLAG = "--gpu-scene"
W, H = 1920, 1080               # the size of the work, never shown at this size
PW, PH = 480, 270               # the picture for the page
SLICE_S = 0.010
LIMIT_S = 1200                  # whatever was asked, never longer

VERT = """#version 330
const vec2 P[3] = vec2[3](vec2(-1.0,-1.0), vec2(3.0,-1.0), vec2(-1.0,3.0));
void main() { gl_Position = vec4(P[gl_VertexID], 0.0, 1.0); }
"""

# The Mandelbulb, lit by two lamps in the colours of the program. No early exit
# anywhere: 64 steps of 4 turns for each pixel, hit or not. The choices are
# made with ?: on ready values, so they cost the same both ways.
FRAG = """#version 330
uniform float T;
uniform vec2 R;
out vec4 C;
mat2 rot(float a) { float c = cos(a), s = sin(a); return mat2(c, -s, s, c); }
vec2 map(vec3 p) {
    p.yz = rot(0.55 + 0.25 * sin(T * 0.17)) * p.yz;
    p.xy = rot(T * 0.19) * p.xy;
    vec3 z = p;
    float dr = 1.0, r = length(z), m = 4.0, live = 1.0, rr = r, dd = 1.0;
    float n = 8.0 + 0.6 * sin(T * 0.23);
    for (int i = 0; i < 4; i++) {
        r = max(length(z), 1e-4);
        live = r > 2.0 ? 0.0 : live;
        float a = acos(clamp(z.z / r, -1.0, 1.0)) * n, b = atan(z.y, z.x) * n;
        float q = pow(min(r, 2.0), n - 1.0);
        dr = q * n * dr + 1.0;
        vec3 w = q * min(r, 2.0) * vec3(sin(a) * cos(b), sin(b) * sin(a), cos(a)) + p;
        z = live > 0.5 ? w : z;
        rr = live > 0.5 ? length(w) : rr;
        dd = live > 0.5 ? dr : dd;
        m = min(m, live > 0.5 ? dot(w, w) : m);
    }
    return vec2(0.5 * log(max(rr, 1e-4)) * rr / dd, m);
}
void main() {
    vec2 u = (gl_FragCoord.xy * 2.0 - R) / R.y;
    vec3 o = vec3(0.0, 0.0, -3.1), d = normalize(vec3(u, 2.35));
    float t = 1.4, g = 0.0;
    vec2 h = vec2(1.0);
    for (int i = 0; i < 64; i++) {
        h = map(o + d * t);
        g += exp(-14.0 * abs(h.x)) * 0.012;
        t = min(t + h.x * 0.85, 6.0);
    }
    vec3 p = o + d * t;
    vec2 e = vec2(0.0060, 0.0);
    vec3 n = normalize(vec3(map(p + e.xyy).x - map(p - e.xyy).x,
                            map(p + e.yxy).x - map(p - e.yxy).x,
                            map(p + e.yyx).x - map(p - e.yyx).x) + 1e-7);
    vec3 a = normalize(vec3(0.7, 0.9, -0.8)), b = normalize(vec3(-0.9, -0.35, -0.45));
    float hit = t < 5.5 ? smoothstep(0.02, 0.002, h.x) : 0.0;
    float pit = clamp(h.y * 1.15, 0.0, 1.0);
    vec3 base = mix(vec3(0.95, 0.36, 0.30), vec3(0.46, 0.30, 0.92), smoothstep(0.15, 0.75, pit));
    vec3 col = base * (0.10 + 1.05 * max(dot(n, a), 0.0)) * (0.30 + 0.80 * pit)
             + vec3(0.04, 0.60, 0.56) * 0.85 * max(dot(n, b), 0.0);
    col += vec3(1.0, 0.94, 0.88) * pow(max(dot(reflect(d, n), a), 0.0), 32.0) * 0.45;
    vec3 back = mix(vec3(0.020, 0.028, 0.046), vec3(0.075, 0.050, 0.140), exp(-1.3 * dot(u, u)));
    C = vec4(pow(mix(back, col, hit) + vec3(0.42, 0.28, 0.95) * min(g, 0.6) * (1.0 - hit) * 0.55, vec3(0.78)), 1.0);
}
"""


# ── the drawing process ───────────────────────────────────────────────────────
class _GL:
    """Just enough OpenGL through ctypes: a hidden window and one shader."""

    NEED = {"glCreateShader": ("I", "I"), "glShaderSource": (None, "IIPP"), "glCompileShader": (None, "I"),
            "glGetShaderiv": (None, "IIP"), "glCreateProgram": ("I", ""), "glAttachShader": (None, "II"),
            "glLinkProgram": (None, "I"), "glGetProgramiv": (None, "IIP"), "glUseProgram": (None, "I"),
            "glGetUniformLocation": ("i", "Is"), "glUniform1f": (None, "if"), "glUniform2f": (None, "iff"),
            "glGenVertexArrays": (None, "iP"), "glBindVertexArray": (None, "I"), "glGenFramebuffers": (None, "iP"),
            "glBindFramebuffer": (None, "II"), "glFramebufferTexture2D": (None, "IIIIi"),
            "glCheckFramebufferStatus": ("I", "I"), "glBlitFramebuffer": (None, "iiiiiiiiII"),
            "glFenceSync": ("P", "II"), "glClientWaitSync": ("I", "PIQ"), "glDeleteSync": (None, "P")}

    def __init__(self):
        from ctypes import wintypes as wt
        self.gl, gdi, user, kern = (ctypes.WinDLL(x) for x in ("opengl32", "gdi32", "user32", "kernel32"))
        P = ctypes.c_void_p
        user.CreateWindowExW.restype, user.GetDC.restype, user.GetDC.argtypes = P, P, [P]
        user.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD] + [ctypes.c_int] * 4 + [P] * 4
        self.gl.wglCreateContext.restype, self.gl.wglCreateContext.argtypes = P, [P]
        self.gl.wglMakeCurrent.argtypes = [P, P]
        self.gl.wglGetProcAddress.restype, self.gl.wglGetProcAddress.argtypes = P, [ctypes.c_char_p]
        gdi.ChoosePixelFormat.argtypes, gdi.SetPixelFormat.argtypes = [P, P], [P, ctypes.c_int, P]
        # an invisible window of a class every Windows has: OpenGL wants one
        hwnd = user.CreateWindowExW(0, "STATIC", "PC Workman benchmark", 0x80000000, 0, 0, 16, 16, None, None, None, None)
        dc = user.GetDC(hwnd)

        class PFD(ctypes.Structure):
            _fields_ = [("nSize", wt.WORD), ("nVersion", wt.WORD), ("dwFlags", wt.DWORD), ("iPixelType", ctypes.c_ubyte),
                        ("cColorBits", ctypes.c_ubyte), ("rest", ctypes.c_ubyte * 13), ("cDepthBits", ctypes.c_ubyte),
                        ("rest2", ctypes.c_ubyte * 4), ("masks", wt.DWORD * 3)]
        pfd = PFD(nSize=ctypes.sizeof(PFD), nVersion=1, dwFlags=0x24, cColorBits=32)        # draw to window, OpenGL
        fmt = gdi.ChoosePixelFormat(dc, ctypes.byref(pfd))
        if not fmt or not gdi.SetPixelFormat(dc, fmt, ctypes.byref(pfd)):
            raise RuntimeError("no pixel format")
        rc = self.gl.wglCreateContext(dc)
        if not rc or not self.gl.wglMakeCurrent(dc, rc):
            raise RuntimeError("no context")
        self.gl.glGetString.restype = ctypes.c_char_p
        self.gl.glReadPixels.argtypes = [ctypes.c_int] * 4 + [ctypes.c_uint] * 2 + [P]
        self.gl.glTexImage2D.argtypes = [ctypes.c_uint] + [ctypes.c_int] * 5 + [ctypes.c_uint] * 2 + [P]
        kinds = {"I": ctypes.c_uint, "i": ctypes.c_int, "f": ctypes.c_float, "P": P, "s": ctypes.c_char_p, "Q": ctypes.c_uint64}
        for name, (res, args) in self.NEED.items():
            at = self.gl.wglGetProcAddress(name.encode())
            if at in (None, 0, 1, 2, 3, 0xFFFFFFFFFFFFFFFF):
                raise RuntimeError("driver without " + name)
            setattr(self, name, ctypes.WINFUNCTYPE(kinds.get(res), *[kinds[a] for a in args])(at))

    def name(self) -> str:
        return (self.gl.glGetString(0x1F01) or b"").decode("latin-1").strip()

    def _shader(self, kind, text):
        s = self.glCreateShader(kind)
        raw = ctypes.c_char_p(text.encode())
        self.glShaderSource(s, 1, ctypes.byref(raw), None)
        self.glCompileShader(s)
        ok = ctypes.c_int(0)
        self.glGetShaderiv(s, 0x8B81, ctypes.byref(ok))
        if not ok.value:
            raise RuntimeError("shader")
        return s

    def prepare(self):
        pr = self.glCreateProgram()
        self.glAttachShader(pr, self._shader(0x8B31, VERT))
        self.glAttachShader(pr, self._shader(0x8B30, FRAG))
        self.glLinkProgram(pr)
        ok = ctypes.c_int(0)
        self.glGetProgramiv(pr, 0x8B82, ctypes.byref(ok))
        if not ok.value:
            raise RuntimeError("program")
        self.glUseProgram(pr)
        self._t = self.glGetUniformLocation(pr, b"T")
        self.glUniform2f(self.glGetUniformLocation(pr, b"R"), float(W), float(H))
        vao = ctypes.c_uint(0)
        self.glGenVertexArrays(1, ctypes.byref(vao))
        self.glBindVertexArray(vao)
        self.big, self.mid, self.small = self._target(W, H), self._target(PW * 2, PH * 2), self._target(PW, PH)
        self.glBindFramebuffer(0x8D40, self.big)
        self.gl.glViewport(0, 0, W, H)
        self.gl.glEnable(0x0C11)                # scissor: a frame is drawn in strips

    def _target(self, w, h):
        tex, fb = ctypes.c_uint(0), ctypes.c_uint(0)
        self.gl.glGenTextures(1, ctypes.byref(tex))
        self.gl.glBindTexture(0x0DE1, tex)
        self.gl.glTexImage2D(0x0DE1, 0, 0x8058, w, h, 0, 0x1908, 0x1401, None)
        self.gl.glTexParameteri(0x0DE1, 0x2801, 0x2601)
        self.gl.glTexParameteri(0x0DE1, 0x2800, 0x2601)
        self.glGenFramebuffers(1, ctypes.byref(fb))
        self.glBindFramebuffer(0x8D40, fb)
        self.glFramebufferTexture2D(0x8D40, 0x8CE0, 0x0DE1, tex, 0)
        if self.glCheckFramebufferStatus(0x8D40) != 0x8CD5:
            raise RuntimeError("framebuffer")
        return fb.value

    def rows(self, y, n, t):
        """Draw n rows of the frame from row y."""
        self.glUniform1f(self._t, t)
        self.gl.glScissor(0, y, W, n)
        self.gl.glDrawArrays(4, 0, 3)

    def fence(self):
        return self.glFenceSync(0x9117, 0)

    def wait(self, sync) -> bool:
        got = self.glClientWaitSync(sync, 1, 5_000_000_000)
        self.glDeleteSync(sync)
        return got in (0x911A, 0x911C)

    def picture(self) -> bytes:
        self.gl.glDisable(0x0C11)
        # halved twice: one step would skip three pixels of four
        self.glBindFramebuffer(0x8CA8, self.big)
        self.glBindFramebuffer(0x8CA9, self.mid)
        self.glBlitFramebuffer(0, 0, W, H, 0, 0, PW * 2, PH * 2, 0x4000, 0x2601)
        self.glBindFramebuffer(0x8CA8, self.mid)
        self.glBindFramebuffer(0x8CA9, self.small)
        self.glBlitFramebuffer(0, 0, PW * 2, PH * 2, 0, PH, PW, 0, 0x4000, 0x2601)
        self.glBindFramebuffer(0x8D40, self.small)
        buf = (ctypes.c_ubyte * (PW * PH * 4))()
        self.gl.glReadPixels(0, 0, PW, PH, 0x1908, 0x1401, buf)
        self.glBindFramebuffer(0x8D40, self.big)
        self.gl.glEnable(0x0C11)
        return bytes(buf)


SOFTWARE = ("gdi generic", "llvmpipe", "basic render", "swiftshader")


def _write(path: str, data: bytes) -> None:
    tmp = path + ".new"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except OSError:
        pass                                    # the page is reading it: the next one will do


def draw(folder: str, seconds: float, parent_alive=lambda: True) -> int:
    out, pic, halt = (os.path.join(folder, n) for n in ("scene.json", "scene.rgba", "scene.stop"))

    def say(**kw):
        _write(out, json.dumps(kw).encode())
    try:
        g = _GL()
        name = g.name()
        if any(s in name.lower() for s in SOFTWARE):
            say(error="software", gpu=name)
            return 2
        g.prepare()
    except Exception as e:
        say(error="driver", why=str(e)[:80])
        return 2
    # how many rows fit into one slice: start with very few and grow
    rows = 8
    for _ in range(14):
        t = time.perf_counter()
        g.rows(0, rows, 0.0)
        if not g.wait(g.fence()):
            say(error="driver", why="no answer")
            return 2
        took = time.perf_counter() - t
        if took > SLICE_S * 0.6 or rows >= H:
            break
        rows = min(H, max(rows + 1, int(rows * min(4.0, SLICE_S * 0.8 / max(took, 1e-5)))))
    t0 = time.perf_counter()
    marks, line, done, y, told, last_pic = [], [], 0, 0, 0.0, 0.0
    per = {"rows": rows, "frames": 1}
    while True:
        now = time.perf_counter() - t0
        if now >= seconds:
            break
        started = time.perf_counter()
        n = 0
        while n < per["rows"] * per["frames"]:
            take = min(per["rows"], H - y)
            g.rows(y, take, 6.0 + (time.perf_counter() - t0))
            y = (y + take) % H
            n += take
            if y == 0 and now - last_pic > 0.45:
                break
        line.append((g.fence(), n))
        if len(line) >= 2:
            sync, k = line.pop(0)
            if not g.wait(sync):
                say(error="driver", why="no answer")
                return 2
            done += k
        spent = time.perf_counter() - started
        if per["rows"] >= H and spent < SLICE_S * 0.5:
            per["frames"] = min(64, per["frames"] + 1)
        elif spent > SLICE_S * 1.8:
            if per["frames"] > 1:
                per["frames"] -= 1
            else:
                per["rows"] = max(2, int(per["rows"] * 0.85))
        elif spent < SLICE_S * 0.7:
            per["rows"] = min(H, per["rows"] + max(1, per["rows"] // 20))
        now = time.perf_counter() - t0
        if y == 0 and now - last_pic > 0.45:
            last_pic = now
            _write(pic, g.picture())
        if now - told > 0.5:
            told = now
            marks.append((round(now, 3), round(done / H, 3)))
            say(gpu=name, t=round(now, 2), marks=marks[-2400:])
            if os.path.exists(halt) or not parent_alive():
                break
    say(gpu=name, t=round(time.perf_counter() - t0, 2), marks=marks[-2400:], done=True)
    return 0


def main(argv) -> int:
    """startup.py --gpu-scene <folder> <seconds> <pid of PC Workman>"""
    try:
        i = argv.index(FLAG)
        folder, seconds, pid = argv[i + 1], min(LIMIT_S, float(argv[i + 2])), int(argv[i + 3])
    except (ValueError, IndexError):
        return 1
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x00100000, False, pid)                       # SYNCHRONIZE: only "does it still run"
    k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    return draw(folder, seconds, lambda: bool(h) and k.WaitForSingleObject(h, 0) == 0x102)


# ── PC Workman's side ─────────────────────────────────────────────────────────
def command(folder: str, seconds: float) -> list:
    args = [FLAG, folder, str(seconds), str(os.getpid())]
    if getattr(sys, "frozen", False):
        return [sys.executable] + args
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return [sys.executable, os.path.join(root, "startup.py")] + args


class Scene:
    """One drawing process and what it reported last."""

    def __init__(self, seconds: float, folder: str = None):
        import tempfile
        self.seconds = min(LIMIT_S, seconds)
        self._own = folder is None
        self.folder = folder or tempfile.mkdtemp(prefix="pcw_scene_")
        self.proc, self._last = None, {}

    def start(self) -> bool:
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
        try:
            self.proc = subprocess.Popen(command(self.folder, self.seconds), env=env, close_fds=True,
                                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            self.proc = None
        return self.proc is not None

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def state(self) -> dict:
        """{"gpu", "t", "marks": [(second, frames so far)], "done"} or {"error"}; {} before the first word."""
        try:
            with open(os.path.join(self.folder, "scene.json"), "rb") as f:
                self._last = json.loads(f.read())
        except (OSError, ValueError):
            pass
        return self._last

    def picture(self):
        """The newest picture as RGBA bytes (PW x PH) or None."""
        try:
            with open(os.path.join(self.folder, "scene.rgba"), "rb") as f:
                d = f.read()
            return d if len(d) == PW * PH * 4 else None
        except OSError:
            return None

    def stop(self) -> None:
        """Ask, wait a moment, then end our own child."""
        if self.alive():
            try:
                open(os.path.join(self.folder, "scene.stop"), "w").close()
                self.proc.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    self.proc.kill()
                    self.proc.wait(timeout=2)
                except (OSError, subprocess.TimeoutExpired):
                    pass
        self.state()
        if self._own:
            import shutil
            shutil.rmtree(self.folder, ignore_errors=True)


def rate(marks: list, a: float, b: float):
    """Frames per second between second a and b, None when too little was seen."""
    got = [m for m in marks or [] if a <= m[0] <= b]
    if len(got) < 3 or got[-1][0] - got[0][0] < 1.0:
        return None
    return (got[-1][1] - got[0][1]) / (got[-1][0] - got[0][0])
