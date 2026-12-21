# ui/components/sidebar_nav.py
"""
PC Workman - sidebar (rebuilt 2026-12-18 for 2.0.0).

  search          opens the quick search (Ctrl+K), see quick_search.py
  groups          WATCH / IMPROVE / HARDWARE instead of one long list
  rows            one Canvas each: a drawn icon, the name, an arrow of its own
  dots            a page that wants something has a red or amber dot
  the icon rail   48 px, the same icons in the same places

The name opens the page and nothing else; the arrow opens or closes the list
(2026-12-18, Marcin's note). The sidebar that hides itself slides out OVER the
page, see the class.
"""
import time
import tkinter as tk
import tkinter.font as tkf

from ui.components import app_icons as _ic
from ui.components.soft_tile import pill as _pill
from utils.fonts import HDR as _HDR, UI as _BODY
from utils.i18n import register_on_change, t, unregister_on_change

# pages opened from somewhere else -> the row that stands for them
PAGE_ROW = {"dashboard": "dashboard", "your_pc": "my_pc", "sensors": "my_pc.sensors", "health_report": "my_pc.health_report",
            "profile": "my_pc", "upgrade_readiness": "my_pc", "monitoring_alerts": "monitoring_alerts",
            "process_center": "process_center", "optimization": "optimization", "turbo_boost": "optimization.turbo",
            "startup_manager": "optimization.startup_mgr", "services_manager": "optimization.services_mgr",
            "step_guides": "optimization.guides", "cleanup": "cleanup", "fan_control": "fan_control",
            "fans_hw_usage": "fan_control.hw_usage", "overclock": "overclock", "benchmark": "benchmark", "first_setup": "first_setup",
            "driver_center": "first_setup", "settings": "settings", "debug_center": "settings"}

PAD = 8                 # px beside a row's ground
ICON_X = 24             # the middle of every icon, the same on the rail
TEXT_X = 43
ARROW_W = 30


class NavRow(tk.Canvas):
    """One row. Everything on it is drawn, so hovering or sliding the sidebar
    lays nothing out. kind: item | sub | group | search | back | logo."""

    def __init__(self, nav, parent, kind, label="", icon=None, arrow=False, primary=False):
        super().__init__(parent, bg=nav.COLORS["bg"], highlightthickness=0, height=10, takefocus=0,
                         cursor="" if kind == "group" else "hand2")
        self.nav, self.kind, self.label, self.icon = nav, kind, label, icon
        self.arrow, self.primary = arrow, primary
        self.active = self.hover = self.expanded = self.hot_arrow = False
        self.dot = None                     # "#hex" while the page wants something
        self.last = False                   # the last row of an open list
        self.font = {"item": (_BODY, 10, "bold") if primary else (_BODY, 10), "sub": (_BODY, 9),
                     "group": (_BODY, 7, "bold"), "search": (_BODY, 9), "back": (_BODY, 9),
                     "logo": (_HDR, 14, "bold")}[kind]
        f = tkf.Font(root=self, font=self.font)
        self.lines = self._wrap(f) if kind in ("item", "sub", "back") else [label]
        line = f.metrics("linespace")
        self.h = {"item": 15, "sub": 11, "group": 13, "search": 15, "back": 11, "logo": 26}[kind] + line * len(self.lines)
        self.line = line
        self.configure(height=self.h)
        self.bind("<Configure>", lambda e=None: self.draw())

    # a name wider than the sidebar takes a second line, never half a word
    def text_room(self) -> int:
        return self.nav.width - TEXT_X - PAD - (ARROW_W if self.arrow else 6)

    def _wrap(self, f) -> list:
        out, cur = [], ""
        for word in self.label.split():
            more = (cur + " " + word).strip()
            if cur and f.measure(more) > self.text_room():
                out.append(cur)
                cur = word
            else:
                cur = more
        return out + [cur]

    def arrow_x(self) -> int:
        """Left edge of the arrow's own button."""
        return self.nav.width - PAD - ARROW_W

    def on_arrow(self, e) -> bool:
        return bool(self.arrow and not self.nav._is_rail and e is not None and e.x >= self.arrow_x())

    def ground(self):
        """(fill, edge, second colour) of the row's ground, None at rest."""
        c = self.nav.COLORS
        if self.active:
            return c["bg_active"], c["edge_active"], c["glow_active"]
        if self.kind == "search":
            return c["bg_hover"] if self.hover else c["field"], c["edge_hover"] if self.hover else c["edge"], None
        if self.hover:
            return c["bg_hover"], None, None
        if self.expanded:
            return c["bg_expanded"], None, None
        return None

    def ink(self) -> str:
        c = self.nav.COLORS
        if self.active:
            return c["text_active"]
        if self.hover or self.expanded:
            return c["text_hover"]
        return c["text_primary"] if self.primary else c["text_sub"] if self.kind == "sub" else c["text"]

    def _pic(self, name, size, color):
        return _ic.icon(name, size, color, master=self)

    def draw(self):
        w, h, c = self.winfo_width(), self.h, self.nav.COLORS
        if w < 10:
            return
        self.delete("all")
        rail = self.nav._is_rail
        mid = h / 2
        if self.kind == "group":
            if rail:
                self.create_line(15, mid + 2, 33, mid + 2, fill=c["edge"])
            else:
                self.create_text(14, h - 3, text=self.label, font=self.font, fill=c["group"], anchor="sw")
            return
        if self.kind == "logo":
            # the red mark of pcworkman.dev (2026-12-19)
            img = _ic.photo(self, ("hck", 38, self.hover), lambda: _ic.hck_mark(38, self.hover))
            if img is not None:
                self.create_image(ICON_X, mid, image=img)
            if not rail:
                from ui.components.soft_tile import line_h
                # bigger letters (1440p, 4K) need more room between the two
                low = max(mid + 10, mid - 7 + (line_h(self, self.font) + line_h(self, (_BODY, 8))) // 2 - 4)
                self.create_text(TEXT_X + 6, mid - 7, text="PC Workman", font=self.font, fill="#ffffff", anchor="w")
                self.create_text(TEXT_X + 6, low, text="HCK_Labs", font=(_BODY, 8), fill=c["text"], anchor="w")
            return
        # the line that ties the pages of one section together
        if self.kind == "sub":
            self.create_line(ICON_X, 0, ICON_X, mid if self.last else h, fill=c["edge"])
            self.create_line(ICON_X, mid, ICON_X + 8, mid, fill=c["edge"])
        g = self.ground()
        if g is not None:
            x0, x1 = (4, w - 4) if rail else (ICON_X + 10 if self.kind == "sub" else PAD, w - PAD)
            size = (int(x1 - x0), int(h - 2))
            img = _ic.photo(self, ("pill",) + size + g, lambda: _pill(size[0], size[1], g[0], g[1], 9, to=g[2]))
            if img is not None:
                self.create_image(x0, 1, image=img, anchor="nw")
        if self.active and self.kind == "item":
            self.create_line(2, mid - 8, 2, mid + 8, fill=c["accent"], width=3, capstyle="round")
        if self.icon:
            col = (c["accent_soft"] if self.active or self.primary else c["text_hover"] if self.hover or self.expanded
                   else c["icon"])
            img = self._pic(self.icon, 16 if self.kind in ("search", "back") else 20, col)
            if img is not None:
                self.create_image(ICON_X, mid, image=img)
        if self.dot:
            self.create_oval(ICON_X + 5, mid - 12, ICON_X + 13, mid - 4, fill=g[0] if g else c["bg"], outline="")
            self.create_oval(ICON_X + 6, mid - 11, ICON_X + 12, mid - 5, fill=self.dot, outline="")
        if rail:
            return
        y = mid - self.line * (len(self.lines) - 1) / 2
        for i, text in enumerate(self.lines):
            self.create_text(TEXT_X, y + i * self.line, text=text, font=self.font, fill=self.ink(), anchor="w")
        if self.kind == "search":
            k = self.create_text(w - PAD - 10, mid, text="Ctrl K", font=(_BODY, 7), fill=c["group"], anchor="e")
            b = self.bbox(k)
            self.create_rectangle(b[0] - 5, b[1] - 1, b[2] + 4, b[3] + 1, outline=c["edge_hover"])
        if self.arrow:
            x = self.arrow_x() + ARROW_W / 2 - 1
            if self.hot_arrow:
                img = _ic.photo(self, ("arrow", int(h - 10)), lambda: _pill(24, int(h - 10), c["accent_icon"], None, 7))
                if img is not None:
                    self.create_image(x, mid, image=img)
            img = self._pic("down" if self.expanded else "right", 14, "#ffffff" if self.hot_arrow else self.ink())
            if img is not None:
                self.create_image(x, mid, image=img)

    def look(self, **state) -> None:
        """Change any of active / hover / expanded / hot_arrow / dot; drawn
        again only when something did change."""
        changed = False
        for k, v in state.items():
            if getattr(self, k) != v:
                setattr(self, k, v)
                changed = True
        if changed:
            self.draw()


class SidebarNav:
    """
    Three frames (2026-12-18): the page is laid out next to `_slot`, which is as
    wide as the sidebar, or as the icon rail when the sidebar hides itself.
    `_clip` lies OVER the page and is the only thing that moves when the sidebar
    slides out, so the page is never laid out again. `frame` inside it holds the
    content at a fixed width.
    """

    RAIL = 48                      # px, icons only
    SLIDE_MS = 120                 # the whole way, by the clock: a late frame jumps ahead, it never adds time
    FRAME_MS = 8

    COLORS = {
        "bg": "#0c0e13",
        "field": "#12161f",         # the search at rest
        "edge": "#222a39",
        "edge_hover": "#36425a",
        "bg_hover": "#171c27",
        "bg_expanded": "#12161f",   # a section with its list open
        "bg_active": "#1a1a2b",     # right end of the open page's ground ...
        "glow_active": "#372a63",   # ... and its left end, by the icon
        "edge_active": "#3d3263",
        "text": "#a3adbd",
        "text_sub": "#8f9aac",
        "text_hover": "#e8ecf3",
        "text_active": "#ffffff",
        "text_primary": "#e8ecf3",  # My PC, the main page (2026-11-20)
        "icon": "#8b97aa",
        "group": "#66728a",
        "accent": "#8b5cf6",        # PC Workman violet
        "accent_soft": "#b69cff",
        "accent_icon": "#7c3aed",
    }

    DOT = {2: "#f87171", 1: "#fbbf24"}

    def __init__(self, parent, width=180, on_navigate=None):
        """on_navigate(page_id, subpage_id) is called for every opened page."""
        self.parent = parent
        self.width = width
        self.on_navigate = on_navigate
        self.on_search = None               # the window opens its quick search
        self.active_item = "dashboard"
        self.expanded_categories = set()
        self.item_widgets = {}
        self._dots = {}                     # {item id: (severity, text)}
        self._tip = self._tip_job = None
        self._ask_box = None

        # Auto-hide state
        self._auto_hide       = False
        self._auto_hide_delay = 3000   # ms before collapsing
        self._collapse_timer  = None
        self._collapsed       = False   # closed, or closing
        self._is_rail         = False   # what the rows are drawn as

        self._slot = None
        self._slide_job = None
        bg = self.COLORS["bg"]
        self._clip = tk.Frame(parent, bg=bg, width=width)
        self._clip.pack_propagate(False)
        self.frame = tk.Frame(self._clip, bg=bg, width=width)
        self.frame.pack_propagate(False)
        self.frame.place(x=0, y=0, relheight=1.0, width=width)
        # the edge against the page it covers, only while it lies over one
        self._edge = tk.Frame(self._clip, bg=self.COLORS["accent_icon"], width=1)

        self._logo = NavRow(self, self.frame, "logo", icon="mark")
        self._logo.pack(fill="x", pady=(10, 4))
        self._logo.bind("<Button-1>", lambda e=None: self._open("dashboard"))
        self._build_search()
        self._build_back_row()
        # Settings is packed BEFORE the page list (2026-12-05). Tk hands out room in packing
        # order, so on a short window (a VM, an old laptop) whatever is packed last is cut
        # first: Settings was last and vanished. Now the list gives way, never Settings.
        self._build_bottom_section()
        self._build_navigation()

        # Register for live language changes
        register_on_change(self.rebuild_nav)

    def _open(self, item_id, sub_id=None):
        self._set_active(f"{item_id}.{sub_id}" if sub_id else item_id)
        try:
            self.frame.update_idletasks()      # the click is seen now, the page may take a moment to build
        except tk.TclError:
            pass
        if self.on_navigate:
            self.on_navigate(item_id, sub_id)

    # ── search, back ──────────────────────────────────────────────────────────
    def _build_search(self):
        self._search = NavRow(self, self.frame, "search", t("nav.search"), "search")
        self._search.pack(fill="x", pady=(2, 6), **({"before": self._back_anchor()} if self._back_anchor() else {}))
        self._hover_binds(self._search)
        self._search.bind("<Button-1>", lambda e=None: self.on_search and self.on_search())

    def _back_anchor(self):
        """After a language change the search is built again above the list."""
        for w in (getattr(self, "_back_row", None), getattr(self, "_nav_view", None)):
            try:
                if w is not None and w.winfo_exists() and w.winfo_manager() == "pack":
                    return w
            except Exception:
                pass
        return None

    @staticmethod
    def _hover_binds(row):
        row.bind("<Enter>", lambda e=None: row.look(hover=True))
        row.bind("<Leave>", lambda e=None: row.look(hover=False))

    def _build_back_row(self):
        """'←  Wróć: Mój PC', shown only when there is a place to go back to
        (2026-11-20). The window sets it with set_back()."""
        self._back_cb = None
        self._back_row = NavRow(self, self.frame, "back", "", "back")
        self._hover_binds(self._back_row)
        self._back_row.bind("<Button-1>", lambda e=None: self._back_cb and self._back_cb())

    def set_back(self, text, callback=None) -> None:
        """Show '←  <text>' (text None hides the row)."""
        try:
            if not text:
                self._back_cb = None
                self._back_row.pack_forget()
                return
            self._back_cb = callback
            r = self._back_row
            r.label = text
            f = tkf.Font(root=r, font=r.font)
            while f.measure(text) > r.text_room() and len(text) > 4:
                text = text[:-2].rstrip("…") + "…"
            r.lines = [text]
            r.draw()
            if not r.winfo_manager():
                r.pack(fill="x", pady=(0, 4), before=self._nav_view)
        except Exception:
            pass

    # ── the list ──────────────────────────────────────────────────────────────
    def _nav_structure(self) -> list:
        """The pages, in order, with translated names.

        2026-11-20 (Marcin's note): My PC is the main button, at the top.
        2026-12-18: three groups by what a person wants to do, and the pages
        that could be reached only from other pages (Cleanup, the Health
        report, TURBO) have places of their own.
        2026-12-19: no list repeats the page its own row opens."""
        return [
            {"id": "my_pc", "label": t("nav.my_pc"), "icon": "pc", "primary": True, "split": True,
             "subitems": [("components", t("nav.my_pc_components")),
                          ("sensors", t("nav.my_pc_sensors")),
                          ("health_report", t("nav.health_report"))]},
            {"id": "dashboard", "label": t("nav.dashboard"), "icon": "home", "subitems": None},
            {"id": "monitoring_alerts", "group": t("nav.group_watch"), "label": t("nav.monitoring"), "icon": "pulse",
             "split": True,
             "subitems": [("all_stats", t("nav.monitoring_all_stats")),
                          ("temperature", t("nav.monitoring_temperature")),
                          ("voltage", t("nav.monitoring_voltage")),
                          ("alerts", t("nav.monitoring_alerts"))]},
            {"id": "process_center", "label": t("nav.process_center"), "icon": "processes", "subitems": None},
            {"id": "optimization", "group": t("nav.group_improve"), "label": t("nav.optimization"), "icon": "bolt",
             "split": True,
             "subitems": [("turbo", t("nav.optimization_turbo")),
                          ("startup_mgr", t("nav.optimization_startup_mgr")),
                          ("services_mgr", t("nav.optimization_services_mgr")),
                          ("guides", t("nav.optimization_guides"))]},
            {"id": "cleanup", "label": t("nav.cleanup"), "icon": "broom", "subitems": None},
            {"id": "fan_control", "group": t("nav.group_hardware"), "label": t("nav.fan_control"), "icon": "fan",
             "split": True,
             "subitems": [("hw_usage", t("nav.fan_control_hw_usage"))]},
            # OVERCLOCK - Headroom Lab (2026-07). Same word in PL and EN.
            {"id": "overclock", "label": "Overclock", "icon": "gauge", "subitems": None},
            {"id": "benchmark", "label": "Benchmark", "icon": "bench", "subitems": None},
            {"id": "first_setup", "label": t("nav.setup"), "icon": "drivers", "subitems": None},
        ]

    def _build_navigation(self):
        """The list sits in a viewport (2026-12-05): on a short window (a VM at
        1024x768 gives a 501 px window) it scrolls with the mouse wheel instead
        of being cut, and a small arrow at the bottom says there is more below.
        Settings is outside the viewport."""
        bg = self.COLORS["bg"]
        self._nav_view = tk.Frame(self.frame, bg=bg)
        self._nav_view.pack(fill="both", expand=True, padx=0)
        self._nav_off = 0
        # items are packed into nav_container, which is placed in the viewport
        self.nav_container = tk.Frame(self._nav_view, bg=bg)
        self.nav_container.place(x=0, y=0, relwidth=1.0)
        self._nav_more = tk.Canvas(self._nav_view, height=18, bg=bg, highlightthickness=0, cursor="hand2")
        self._nav_more.bind("<Button-1>", lambda e=None: self._nav_scroll(-3))
        self._nav_more.bind("<Configure>", lambda e=None: self._draw_more())
        self._nav_view.bind("<Configure>", lambda e=None: self._nav_clamp())
        self.nav_container.bind("<Configure>", lambda e=None: self._nav_clamp())

        self._groups = []
        for item in self._nav_structure():
            if item.get("group"):
                g = NavRow(self, self.nav_container, "group", item["group"])
                g.pack(fill="x", pady=(5, 1))
                self._groups.append(g)
            self._create_nav_item(item)
        self._nav_wheel(self._nav_view)
        self._show_dots()

    def _draw_more(self):
        cv = self._nav_more
        cv.delete("all")
        img = _ic.icon("down", 14, self.COLORS["accent_soft"], master=cv)
        if img is not None:
            cv.create_image(cv.winfo_width() / 2, 9, image=img)

    # ── scrolling the list on a short window ──────────────────────────────────
    _WHEEL_TAG = "PCWSidebarNavWheel"

    def _nav_wheel(self, widget) -> None:
        """Give widget and everything inside it the wheel tag (never bind_all)."""
        try:
            tags = widget.bindtags()
            if self._WHEEL_TAG not in tags:
                widget.bindtags((self._WHEEL_TAG,) + tuple(tags))
            for child in widget.winfo_children():
                self._nav_wheel(child)
            widget.bind_class(self._WHEEL_TAG, "<MouseWheel>",
                              lambda e=None: self._nav_scroll(1 if getattr(e, "delta", 0) > 0 else -1))
        except Exception:
            pass

    def _nav_scroll(self, steps: int) -> None:
        self._nav_off += steps * 40
        self._nav_clamp()

    def _nav_clamp(self) -> None:
        try:
            if not self._nav_view.winfo_exists():
                return
            view = self._nav_view.winfo_height()
            need = self.nav_container.winfo_reqheight()
        except Exception:
            return
        lowest = min(0, view - need)
        self._nav_off = max(lowest, min(0, self._nav_off))
        try:
            self.nav_container.place_configure(y=self._nav_off)
            if self._nav_off > lowest + 2:
                # the whole width: over a name it was hard to read either
                self._nav_more.place(x=0, rely=1.0, anchor="sw", relwidth=1.0)
                self._nav_more.lift()
            else:
                self._nav_more.place_forget()
        except Exception:
            pass

    def _nav_show(self, item_id) -> None:
        """Scroll so an opened section is in view, its heading first."""
        w = self.item_widgets.get(item_id)
        try:
            frame = w["btn"].master if w else None
            if frame is None:
                return
            self.nav_container.update_idletasks()
            top, h = frame.winfo_y(), frame.winfo_reqheight()
            view = self._nav_view.winfo_height()
            if top + h + self._nav_off > view:
                self._nav_off = view - (top + h)
            if top + self._nav_off < 0:
                self._nav_off = -top
            self._nav_clamp()
        except Exception:
            pass

    def _create_nav_item(self, item):
        """One page, with its list (closed) when it has one."""
        item_id = item["id"]
        has_subitems = item["subitems"] is not None
        item_frame = tk.Frame(self.nav_container, bg=self.COLORS["bg"])
        item_frame.pack(fill="x")
        row = NavRow(self, item_frame, "item", item["label"], item["icon"], arrow=has_subitems,
                     primary=item.get("primary", False))
        row.pack(fill="x")
        self.item_widgets[item_id] = {
            "btn": row,
            # built on the first opening (2026-07): nobody needs forty hidden rows at the start
            "subitems_frame": tk.Frame(item_frame, bg=self.COLORS["bg"]) if has_subitems else None,
            "has_subitems": has_subitems,
            "split": has_subitems and item.get("split", False),
            "primary": item.get("primary", False),
            "subitems_spec": item["subitems"] if has_subitems else None,
            "subitems_built": False,
        }
        self._row_binds(row, item_id)

    def _row_binds(self, row, item_id):
        def click(e=None):
            if row.on_arrow(e):
                self._toggle_category(item_id)
            else:
                self._handle_item_click(item_id)

        def move(e=None):
            row.look(hover=True, hot_arrow=row.on_arrow(e))

        def leave(e=None):
            row.look(hover=False, hot_arrow=False)
            self._tip_hide()

        def enter(e=None):
            move(e)
            self._tip_soon(item_id)
        row.bind("<Button-1>", click)
        row.bind("<Enter>", enter)
        row.bind("<Motion>", move)
        row.bind("<Leave>", leave)

    def _ensure_subitems(self, item_id):
        """Build a section's rows on demand, once."""
        w = self.item_widgets.get(item_id)
        if not w or not w.get("has_subitems") or w.get("subitems_built"):
            return
        spec = w.get("subitems_spec") or []
        for i, (sub_id, label) in enumerate(spec):
            full_id = f"{item_id}.{sub_id}"
            row = NavRow(self, w["subitems_frame"], "sub", label)
            row.last = i == len(spec) - 1
            row.pack(fill="x")
            self.item_widgets[full_id] = {"btn": row, "is_subitem": True}
            self._hover_binds(row)
            row.bind("<Button-1>", lambda e=None, fid=full_id: self._handle_subitem_click(fid))
        w["subitems_built"] = True

    def _handle_item_click(self, item_id):
        w = self.item_widgets.get(item_id)
        if not w:
            return
        self._tip_hide()
        if w["has_subitems"] and not w.get("split"):
            self._toggle_category(item_id)
        else:
            self._open(item_id)

    def _handle_subitem_click(self, full_id):
        parent_id, _, sub_id = full_id.partition(".")
        self._open(parent_id, sub_id or None)

    def _is_marked(self, item_id) -> bool:
        """The row of the open page: itself, or the section of an open subpage
        whose list is closed (on the rail every list is)."""
        act = self.active_item or ""
        return act == item_id or (act.startswith(item_id + ".")
                                  and (self._is_rail or item_id not in self.expanded_categories))

    def _toggle_category(self, item_id):
        if item_id in self.expanded_categories:
            self._collapse_category(item_id)
        else:
            self._expand_category(item_id)

    def _expand_category(self, item_id):
        """Open a section's list and close any other."""
        w = self.item_widgets.get(item_id)
        if not w or not w.get("subitems_frame"):
            return
        for other_id in list(self.expanded_categories):
            if other_id != item_id:
                self._collapse_category(other_id)
        self._ensure_subitems(item_id)
        self.expanded_categories.add(item_id)
        if not self._collapsed:            # the icon rail has no room for a list
            w["subitems_frame"].pack(fill="x")
        self._nav_wheel(w["subitems_frame"])
        self._nav_show(item_id)
        self._repaint_active()

    def _collapse_category(self, item_id):
        w = self.item_widgets.get(item_id)
        if not w or not w.get("subitems_frame"):
            return
        self.expanded_categories.discard(item_id)
        w["subitems_frame"].pack_forget()
        self._repaint_active()         # closing a list must not hide where you are

    def _set_active(self, item_id):
        self.active_item = item_id
        # a link can lead to a page in a section never opened so far: its row
        # does not exist yet, build it so the mark lands
        if "." in (item_id or ""):
            self._ensure_subitems(item_id.split(".", 1)[0])
        self._repaint_active()

    def _repaint_active(self):
        """Every row as it should look now."""
        for iid, w in self.item_widgets.items():
            w["btn"].look(active=self._is_marked(iid),
                          expanded=iid in self.expanded_categories and not self._is_rail)

    # ── dots: pages that want something ───────────────────────────────────────
    def set_dots(self, dots: dict) -> None:
        """{item id: (severity 1 | 2, one line of text)}"""
        self._dots = dict(dots or {})
        self._show_dots()

    def _show_dots(self):
        for iid, w in self.item_widgets.items():
            if not w.get("is_subitem"):
                d = self._dots.get(iid)
                w["btn"].look(dot=self.DOT.get(d[0]) if d else None)

    def _tip_soon(self, item_id):
        self._tip_hide()
        if item_id in self._dots:
            try:
                self._tip_job = self.frame.after(450, lambda: self._tip_show(item_id))
            except Exception:
                pass

    def _tip_show(self, item_id):
        self._tip_job = None
        row, d = self.item_widgets.get(item_id, {}).get("btn"), self._dots.get(item_id)
        if row is None or d is None:
            return
        try:
            tip = tk.Toplevel(self.frame)
            tip.overrideredirect(True)
            tip.attributes("-topmost", True)
            tk.Label(tip, text=d[1], font=(_BODY, 9), bg="#151a24", fg="#e8ecf3", justify="left", padx=10, pady=6,
                     wraplength=300, highlightthickness=1, highlightbackground=self.DOT[d[0]]).pack()
            tip.geometry(f"+{row.winfo_rootx() + self._clip.winfo_width() + 4}+{row.winfo_rooty() + 2}")
            self._tip = tip
        except Exception:
            self._tip = None

    def _tip_hide(self):
        try:
            if self._tip_job is not None:
                self.frame.after_cancel(self._tip_job)
            if self._tip is not None:
                self._tip.destroy()
        except Exception:
            pass
        self._tip = self._tip_job = None

    # ── one question: should it hide itself? ──────────────────────────────────
    def ask_to_hide(self, answer) -> None:
        """A small card above Settings; answer(True | False) once."""
        if self._ask_box is not None or self._auto_hide:
            return
        bg, edge = self.COLORS["field"], self.COLORS["edge_active"]
        box = self._ask_box = tk.Frame(self.frame, bg=bg, highlightthickness=1, highlightbackground=edge)
        tk.Label(box, text=t("nav.hide_ask"), font=(_BODY, 9, "bold"), bg=bg, fg="#e8ecf3", anchor="w", justify="left",
                 wraplength=self.width - 40).pack(fill="x", padx=10, pady=(8, 2))
        tk.Label(box, text=t("nav.hide_why"), font=(_BODY, 8), bg=bg, fg=self.COLORS["text"], anchor="w", justify="left",
                 wraplength=self.width - 40).pack(fill="x", padx=10)
        line = tk.Frame(box, bg=bg)
        line.pack(fill="x", padx=10, pady=(6, 9))

        def say(yes):
            self._ask_close()
            answer(yes)
        for text, yes, b, f in ((t("nav.hide_yes"), True, self.COLORS["accent_icon"], "#ffffff"),
                                (t("nav.hide_no"), False, "#222a39", "#d5dbe6")):
            lb = tk.Label(line, text=text, font=(_BODY, 8, "bold"), bg=b, fg=f, padx=9, pady=3, cursor="hand2")
            lb.pack(side="left", padx=(0, 6))
            lb.bind("<Button-1>", lambda e=None, y=yes: say(y))
        box.pack(side="bottom", fill="x", padx=PAD, pady=(0, 4), before=self._nav_view)

    def _ask_close(self):
        if self._ask_box is not None:
            try:
                self._ask_box.destroy()
            except Exception:
                pass
            self._ask_box = None

    def _build_bottom_section(self):
        """Settings, always in sight."""
        row = NavRow(self, self.frame, "item", t("nav.settings"), "gear")
        before = {"before": self._back_anchor()} if self._back_anchor() else {}
        row.pack(fill="x", side="bottom", pady=(4, 10), **before)
        sep = tk.Frame(self.frame, bg=self.COLORS["edge"], height=1)
        sep.pack(fill="x", padx=12, pady=(4, 0), side="bottom", **before)
        self._bottom = (row, sep)
        self.item_widgets["settings"] = {"btn": row, "has_subitems": False}
        self._row_binds(row, "settings")

    def rebuild_nav(self) -> None:
        """The language changed: every row with its new name."""
        self._tip_hide()
        self._ask_close()
        for w in (self._nav_view, self._search) + self._bottom:
            try:
                w.destroy()
            except Exception:
                pass
        self.item_widgets.clear()
        self._build_search()
        self._build_bottom_section()      # packed before the list, see __init__
        self._build_navigation()
        for iid in list(self.expanded_categories):
            self._expand_category(iid)
        self._set_active(self.active_item)

    def destroy(self) -> None:
        """Clean up language-change callback registration."""
        unregister_on_change(self.rebuild_nav)
        self._cancel_auto_collapse()
        self._tip_hide()
        for w in (self._clip, self._slot):
            try:
                if w is not None:
                    w.destroy()
            except Exception:
                pass

    def pack(self, **kwargs):
        """Keep room for the sidebar next to the page and lay it on top."""
        self._slot = tk.Frame(self.parent, bg=self.COLORS["bg"],
                              width=self.RAIL if self._auto_hide else self.width)
        self._slot.pack_propagate(False)
        self._slot.pack(**kwargs)
        self._clip.place(x=0, y=0, relheight=1.0, width=self.width)
        self._clip.lift()

    def arrived(self, page_id) -> None:
        """The window shows page_id, whoever opened it: mark its row. A row of
        the same section that has no page of its own (Temperature in
        Monitoring) stays marked."""
        row = "monitoring_alerts.all_stats" if str(page_id).startswith("activity_") else PAGE_ROW.get(page_id)
        act = self.active_item or ""
        if row is None or act == row:
            return
        own = {r: p for p, r in PAGE_ROW.items() if "." in r}
        if act.startswith(row + ".") and act not in own and act != "monitoring_alerts.all_stats":
            return
        self._set_active(row)

    def step_order(self) -> list:
        """The top-level pages in sidebar order, for the keyboard."""
        return [it["id"] for it in self._nav_structure()]

    @staticmethod
    def next_page(order: list, current, direction: int):
        """The page `direction` steps from `current` (wrapping). A subpage
        ("my_pc.sensors") counts as its section."""
        if not order:
            return None
        cur = (current or "").split(".", 1)[0]
        if cur not in order:
            return order[0] if direction > 0 else order[-1]
        return order[(order.index(cur) + direction) % len(order)]

    def step(self, direction: int):
        """Up / Down / W / S in the main window (2026-11-28, Marcin's list,
        as in Scaling Laws): open the previous or next sidebar page."""
        target = self.next_page(self.step_order(), getattr(self, "active_item", None), direction)
        if target:
            self._handle_item_click(target)
        return target

    def set_active_page(self, page_id, subpage_id=None):
        """Set active page programmatically."""
        if subpage_id:
            full_id = f"{page_id}.{subpage_id}"
            # the list stays as the user left it; a closed section is marked itself
            self._set_active(full_id)
        else:
            self._set_active(page_id)

    # ── Auto-hide sidebar ─────────────────────────────────────────────────────

    def set_auto_hide(self, enabled: bool, delay_ms: int = 500) -> None:
        """
        Enable / disable mouse-leave auto-collapse.
        The page gets the room of a 48 px icon rail at once and keeps it; the
        sidebar slides out over the page under the pointer and back delay_ms
        after the pointer left.
        """
        self._auto_hide       = enabled
        self._auto_hide_delay = delay_ms
        if self._slot is not None:
            self._slot.config(width=self.RAIL if enabled else self.width)

        if enabled:
            self._ask_close()                  # answered in Settings
            self.frame.bind("<Enter>", self._on_sidebar_enter)
            if not self._collapsed:
                self._float(True)
                self._watch()
        else:
            self.frame.unbind("<Enter>")
            self._cancel_auto_collapse()
            if self._collapsed:
                self._expand_sidebar(slide=False)
            self._float(False)

    def _float(self, on: bool) -> None:
        """Over the page: a thin edge tells where the sidebar ends."""
        try:
            if on:
                self._clip.lift()
                self._edge.place(relx=1.0, y=0, anchor="ne", relheight=1.0, width=1)
                self._edge.lift()
            else:
                self._edge.place_forget()
        except Exception:
            pass

    def _pointer_inside(self) -> bool:
        try:
            x = self._clip.winfo_pointerx() - self._clip.winfo_rootx()
            y = self._clip.winfo_pointery() - self._clip.winfo_rooty()
            return 0 <= x < self.width and 0 <= y < self._clip.winfo_height()
        except Exception:
            return True

    def _watch(self, outside_ms: int = 0) -> None:
        """While it lies open over the page: close it once the pointer has been
        away long enough. Asked, not told: a <Leave> is lost when the pointer
        leaves the window fast, and then the sidebar stayed open."""
        self._collapse_timer = None
        if not self._auto_hide or self._collapsed:
            return
        outside_ms = 0 if self._pointer_inside() else outside_ms + 100
        if outside_ms > self._auto_hide_delay:
            self._collapse_sidebar()
            return
        try:
            self._collapse_timer = self.frame.after(100, lambda: self._watch(outside_ms))
        except Exception:
            pass

    def _on_sidebar_enter(self, event=None) -> None:
        """The pointer came over the rail: slide out over the page."""
        if self._collapsed:
            self._expand_sidebar()

    def _cancel_auto_collapse(self) -> None:
        if self._collapse_timer is not None:
            try:
                self.frame.after_cancel(self._collapse_timer)
            except Exception:
                pass
            self._collapse_timer = None

    def _rail(self, on: bool) -> None:
        """Icons only at 48 px. The rows keep their places and heights, so no
        icon jumps when the sidebar opens; only open lists step aside."""
        self._is_rail = on
        for iid, w in self.item_widgets.items():
            sub = w.get("subitems_frame")
            if sub is not None:
                if on:
                    sub.pack_forget()
                elif iid in self.expanded_categories:
                    sub.pack(fill="x")
        for iid, w in self.item_widgets.items():
            row, state = w["btn"], (self._is_marked(iid), iid in self.expanded_categories and not on)
            if row.master.winfo_manager():
                row.active, row.expanded = state
                row.draw()                     # once
            else:
                row.look(active=state[0], expanded=state[1])      # in a closed list
        for row in [self._logo, self._search, self._back_row] + self._groups:
            row.draw()

    def _collapse_sidebar(self) -> None:
        """Shrink to the icon rail (48 px). The page does not move."""
        if not self._auto_hide:
            return
        self._cancel_auto_collapse()

        def _rail_now():
            if not self._collapsed:
                return                         # opened again on the way
            self._rail(True)
            self.frame.place_configure(width=self.RAIL)
            self._edge.place_forget()
        self._collapsed = True
        self._tip_hide()
        self._slide(self.width, self.RAIL, _rail_now)

    def _expand_sidebar(self, slide: bool = True) -> None:
        """Back to full width, over the page when it hides itself."""
        was, self._collapsed = self._collapsed, False
        self._cancel_auto_collapse()
        try:
            if was:
                self._rail(False)
                self.frame.place_configure(width=self.width)
        except Exception:
            pass
        if self._auto_hide:
            self._float(True)
            self._watch()
        self._slide(self._clip.winfo_width() if slide else self.width, self.width)

    def _slide(self, start: int, end: int, done=None) -> None:
        """Move the edge of the clip. Nothing inside or beside it is laid out
        again, whatever the step."""
        if self._slide_job is not None:
            try:
                self.frame.after_cancel(self._slide_job)
            except Exception:
                pass
            self._slide_job = None
        began, way = time.perf_counter(), self.SLIDE_MS / 1000 if start != end else 0
        at = [None]

        def _step():
            self._slide_job = None
            try:
                t = min(1.0, (time.perf_counter() - began + 0.016) / way) if way else 1.0
                x = round(start + (end - start) * (1 - (1 - t) ** 3))
                if x != at[0]:
                    at[0] = x
                    self._clip.place_configure(width=x)
                if t < 1.0:
                    self._slide_job = self.frame.after(self.FRAME_MS, _step)
                elif done:
                    done()
            except tk.TclError:
                pass
        _step()
