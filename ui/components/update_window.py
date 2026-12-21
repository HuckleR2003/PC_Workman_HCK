"""ui/components/update_window.py - "Check for updates" (2.0.0, 2026-12-18).

One question, one answer: a large sign for the state, the way from your
version to the newest one, what is new in it, and the button that fits how
this copy was installed (the Microsoft Store updates itself, the GitHub
version is downloaded).

The check itself is core/update_check.py: one request to GitHub, only after a
click, or at once when the user agreed before and came by a link. Nothing is
downloaded or installed from here; the buttons open the Store or the browser.

    UpdateWindow(app, auto_check=False)
"""
from __future__ import annotations

import datetime
import os
import tkinter as tk
import webbrowser

from ui.components import app_icons as _ic
from ui.components.modern_tile import mix
from ui.components.soft_tile import PillButton
from utils.fonts import HDR as _HDR, UI as _BODY

BG, PANEL, LINE = "#0b1018", "#111927", "#1e2a3d"
TEXT, READ, SOFT = "#f1f5f9", "#b6c3d5", "#8fa0b8"
W, HERO = 580, 150
GREEN, AMBER, BLUE, RED, GREY = "#10b981", "#f59e0b", "#3b82f6", "#ef4444", "#64748b"

# state -> colour and sign
LOOK = {"ask": (BLUE, "globe"), "busy": (BLUE, "globe"), "same": (GREEN, "check"), "newer": (AMBER, "up"),
        "ahead": (BLUE, "flask"), "network_off": (GREY, "plug"), "unknown": (GREY, "globe"), "error": (RED, "plug")}

def _pl() -> bool:
    try:
        from utils.i18n import get_lang
        return get_lang() != "en"
    except Exception:
        return True


def tx(key: str, **kw) -> str:
    from utils.i18n import t
    return t("update_window." + key, **kw)


def _date(iso: str) -> str:
    try:
        return datetime.date.fromisoformat(iso[:10]).strftime("%d.%m.%Y" if _pl() else "%d %b %Y")
    except (ValueError, TypeError):
        return ""


def emblem(size: int, color: str, sign: str, turn=None):
    """The round sign: a metal ring, a coloured core, the icon. turn = angle of
    the light that runs round while the answer is on its way."""
    from PIL import Image, ImageDraw, ImageFilter
    k = 3
    s = size * k
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    glow = Image.new("L", (s, s), 0)
    ImageDraw.Draw(glow).ellipse((s * .10, s * .10, s * .90, s * .90), fill=120)
    im.paste(Image.new("RGBA", (s, s), _ic.rgb(color) + (255,)), (0, 0), glow.filter(ImageFilter.GaussianBlur(s * .05)))
    d = ImageDraw.Draw(im)
    d.ellipse((s * .12, s * .12, s * .88, s * .88), fill=_ic.rgb(mix(color, "#0b1018", .55)) + (255,))
    grad = Image.linear_gradient("L").resize((s, s))
    core = Image.composite(Image.new("RGBA", (s, s), _ic.rgb(mix(color, "#05070b", .45)) + (255,)),
                           Image.new("RGBA", (s, s), _ic.rgb(mix(color, "#ffffff", .18)) + (255,)), grad)
    m = Image.new("L", (s, s), 0)
    ImageDraw.Draw(m).ellipse((s * .17, s * .17, s * .83, s * .83), fill=255)
    im.paste(core, (0, 0), m)
    if turn is not None:
        for i in range(24):
            a = turn - i * 5
            d.arc((s * .125, s * .125, s * .875, s * .875), a - 5.5, a, fill=_ic.rgb(mix("#ffffff", color, i / 24)) + (255,), width=int(s * .035))
    im = im.resize((size, size), Image.LANCZOS)
    g = int(size * .36)
    if sign == "check":
        big = Image.new("RGBA", (g * k, g * k), (255, 255, 255, 0))
        q = g * k
        ImageDraw.Draw(big).line([(q * .10, q * .54), (q * .40, q * .82), (q * .92, q * .20)], fill=(255, 255, 255, 255), width=int(q * .15), joint="curve")
        ic = big.resize((g, g), Image.LANCZOS)
    else:
        ic = _ic.draw(sign, g, "#ffffff", tone=.25)
    im.alpha_composite(ic, ((size - g) // 2, (size - g) // 2))
    return im


def hero_ground(w: int, h: int, color: str):
    """A dark plate with a light of the state's colour on the left."""
    from PIL import Image, ImageDraw, ImageFilter
    im = Image.new("RGB", (w, h), _ic.rgb("#0d1420"))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).ellipse((-h * .9, -h * .7, h * 1.9, h * 1.7), fill=70)
    im.paste(Image.new("RGB", (w, h), _ic.rgb(color)), (0, 0), m.filter(ImageFilter.GaussianBlur(h * .35)))
    return im


class UpdateWindow:
    def __init__(self, app, auto_check: bool = False):
        from core import update_check
        from utils.app_version import APP_VERSION, RELEASE_DATE
        self.app, self.uc = app, update_check
        self.version, self.date = APP_VERSION, _date(RELEASE_DATE)
        try:
            from utils.install_kind import kind
            self.store = kind() == "store"
        except Exception:
            self.store = False
        self.state, self.res, self._turn, self._job = "ask", {}, 0, None
        root = app.root
        w = self.w = tk.Toplevel(root)
        w.withdraw()
        w.title(tx("title"))
        w.configure(bg=BG)
        w.resizable(False, False)
        w.transient(root)
        w.bind("<Escape>", lambda e=None: self.close())
        w.protocol("WM_DELETE_WINDOW", self.close)
        self.hero = tk.Canvas(w, width=W, height=HERO, bg="#0d1420", highlightthickness=0)
        self.hero.pack(fill="x")
        self.way = tk.Canvas(w, width=W, height=78, bg=BG, highlightthickness=0)
        self.way.pack(fill="x")
        self.body = tk.Frame(w, bg=BG)
        self.body.pack(fill="x", padx=24)
        self.remember = tk.BooleanVar(master=w, value=update_check.consent_given())
        foot = tk.Frame(w, bg="#0d121b")
        foot.pack(side="bottom", fill="x")
        tk.Checkbutton(foot, text=tx("remember"), variable=self.remember, command=lambda: self.uc.set_consent(bool(self.remember.get())),
                       bg="#0d121b", fg=READ, selectcolor=PANEL, activebackground="#0d121b", activeforeground=TEXT, font=(_BODY, 9),
                       bd=0, highlightthickness=0, anchor="w").pack(fill="x", padx=20, pady=(9, 0))
        self.last = tk.Label(foot, text="", font=(_BODY, 8), bg="#0d121b", fg=SOFT, anchor="w")
        self.last.pack(fill="x", padx=24, pady=(0, 10))
        known = update_check.last_result()
        if known:
            self.show(known["status"], known)
        else:
            self.show("ask")
        x = root.winfo_rootx() + (root.winfo_width() - W) // 2
        w.geometry(f"+{max(0, x)}+{max(0, root.winfo_rooty() + 50)}")
        w.deiconify()
        w.lift()
        try:
            w.grab_set()
        except tk.TclError:
            pass
        if auto_check and update_check.consent_given():
            w.after(200, self.check)

    def close(self):
        if self._job is not None:
            try:
                self.w.after_cancel(self._job)
            except tk.TclError:
                pass
        self.w.destroy()

    # ── the question ──────────────────────────────────────────────────────────
    def check(self):
        if self.state == "busy":
            return
        self.show("busy")
        from ui import bg
        bg.run(self.w, self.uc.check_now, lambda r: self.show(r["status"], r),
               fail=lambda exc=None: self.show("error"), name="update")

    # ── the answer ────────────────────────────────────────────────────────────
    def show(self, state: str, res: dict = None):
        self.state = state if state in LOOK else "error"
        self.res = res or {}
        self._hero()
        self._way()
        self._fill()
        at = self.res.get("checked_at") or (self.uc.last_result() or {}).get("checked_at")
        self.last.config(text=tx("last", d=at) if at else tx("never"))
        if self.state == "busy" and self._job is None:
            self._spin()

    def _spin(self):
        self._job = None
        if self.state == "busy" and self.w.winfo_exists():
            self._turn = (self._turn + 14) % 360
            self._hero()
            self._job = self.w.after(45, self._spin)

    def _hero(self):
        cv, (color, sign) = self.hero, LOOK[self.state]
        cv.delete("all")
        ground = _ic.photo(cv, ("update", color), lambda: hero_ground(W, HERO, color))
        if ground is not None:
            cv.create_image(0, 0, image=ground, anchor="nw")
        try:
            from PIL import ImageTk
            self._emblem = ImageTk.PhotoImage(emblem(112, color, sign, self._turn if self.state == "busy" else None), master=cv)
            cv.create_image(76, HERO // 2, image=self._emblem)
        except Exception:
            self._emblem = None
        x, room = 148, W - 148 - 22
        cv.create_text(x, HERO / 2 - 4, text=tx(self.state), font=(_HDR, 17, "bold"), fill=TEXT, anchor="sw", width=room)
        cv.create_text(x, HERO / 2 + 4, text=tx(self.state + "_sub"), font=(_BODY, 10), fill=READ, anchor="nw", width=room)
        cv.create_line(0, HERO - 1, W, HERO - 1, fill=mix("#0d1420", color, .5))

    def _way(self):
        """Yours -> newest, and where the gap is."""
        cv, (color, _) = self.way, LOOK[self.state]
        cv.delete("all")
        latest = self.res.get("latest") or ""
        known = bool(latest) and self.state in ("same", "newer", "ahead")
        y, x0, x1 = 30, 92, W - 92
        cv.create_line(x0, y, x1, y, fill=LINE, width=3)
        if known:
            if self.state == "newer":
                n = 14
                for i in range(n):              # the part still ahead of you
                    a = x0 + (x1 - x0) * i / n
                    cv.create_line(a + 4, y, a + (x1 - x0) / n - 4, y, fill=mix(GREY, color, i / n), width=3)
            else:
                cv.create_line(x0, y, x1, y, fill=color, width=3)

        def stop(x, name, number, when, col, full):
            cv.create_oval(x - 8, y - 8, x + 8, y + 8, fill=col if full else BG, outline=col, width=3)
            side = "w" if x < W / 2 else "e"
            tx_ = 24 if side == "w" else W - 24
            cv.create_text(tx_, y + 27, text=f"{name}  {number}" + (f"  ·  {when}" if when else ""), font=(_BODY, 9, "bold"), fill=TEXT if number != "?" else SOFT, anchor=side)
        stop(x0, tx("yours"), self.version, self.date, GREEN if self.state in ("same", "ahead") else BLUE, True)
        stop(x1, tx("newest"), latest if known else "?", _date(self.res.get("published") or "") if known else "", color if known else GREY, known and self.state != "newer")

    def _fill(self):
        for c in self.body.winfo_children():
            c.destroy()
        st = self.state
        newer = st == "newer"
        if newer:
            v = self.res.get("latest", "")
            got = self.uc.notes(self.res.get("body") or "")
            if got:
                box = tk.Frame(self.body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
                box.pack(fill="x", pady=(2, 10))
                h = tk.Frame(box, bg=PANEL)
                h.pack(fill="x", padx=14, pady=(10, 4))
                tk.Label(h, text=tx("news", v=v), font=(_HDR, 10, "bold"), bg=PANEL, fg=TEXT).pack(side="left")
                tk.Label(h, text=tx("notes_lang"), font=(_BODY, 8), bg=PANEL, fg=SOFT).pack(side="left", padx=(8, 0))
                for line in got:
                    r = tk.Frame(box, bg=PANEL)
                    r.pack(fill="x", padx=14, pady=1)
                    tk.Label(r, text="•", font=(_BODY, 10, "bold"), bg=PANEL, fg=AMBER).pack(side="left", anchor="n")
                    tk.Label(r, text=line, font=(_BODY, 9), bg=PANEL, fg=READ, justify="left", anchor="w", wraplength=W - 110).pack(side="left", padx=(8, 0))
                tk.Frame(box, bg=PANEL, height=9).pack()
            tk.Label(self.body, text=tx("from_store" if self.store else "from_exe"), font=(_BODY, 9), bg=BG, fg=READ, justify="left",
                     anchor="w", wraplength=W - 50).pack(fill="x", pady=(0, 10))
        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x", pady=(0, 16))
        self.buttons = []

        def button(text, fill, hot, cmd):
            b = PillButton(row, text, fill, hot, cmd, height=36, font=(_HDR, 10, "bold"), pad=38)
            b.pack(side="left", padx=(0, 8))
            self.buttons.append(b)
        if newer:
            if self.store:
                button(tx("store"), "#b45309", AMBER, self.open_store)
            else:
                button(tx("get", v=self.res.get("latest", "")), "#b45309", AMBER, self.open_release)
        if st != "busy":
            quiet = newer or st == "same"
            button(tx("go" if st == "ask" else "again"), "#1e2a3d" if quiet else "#1d4ed8", "#33415a" if quiet else BLUE, self.check)
        if not newer:
            if self.store:
                button(tx("store"), "#1e2a3d", "#33415a", self.open_store)
            button(tx("github"), "#1e2a3d", "#33415a", self.open_release)

    # ── the ways out ──────────────────────────────────────────────────────────
    def open_release(self):
        webbrowser.open(self.uc.safe_url(self.res.get("url")))

    def open_store(self):
        from core.review_ask import STORE_ID
        try:
            os.startfile(f"ms-windows-store://pdp/?ProductId={STORE_ID}")
        except OSError:
            webbrowser.open(f"https://apps.microsoft.com/detail/{STORE_ID}")
