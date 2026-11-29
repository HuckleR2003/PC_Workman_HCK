# ui/components/sidebar_nav.py
"""
PC Workman - Sidebar Navigation Component (Snyk Evo Style)
Fixed sidebar with hierarchical navigation and HCK_Labs branding.
"""

from utils.fonts import UI as _FONT_UI, HDR as _FONT_HDR, HEAVY as _FONT_HEAVY, LIGHT as _FONT_LIGHT  # noqa: F401
import tkinter as tk

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = None
    ImageTk = None

from utils.i18n import t, register_on_change, unregister_on_change
from ui.components.fit import wrap_to_width as _wrap_to_width

# ── Font system ────────────────────────────────────────────────────────────────
try:
    from utils.fonts import UI as _UIF, MONO as _MONOF
except ImportError:
    _UIF, _MONOF = _FONT_UI, "Consolas"
_HDR  = _FONT_HDR
_BODY = _UIF
_MONO = _MONOF


class SidebarNav:
    """
    Fixed Snyk Evo-style navigation sidebar.
    - HCK_Labs logo at the top
    - Hierarchical navigation with categories and subcategories
    - Hover effects and active states
    """

    # Snyk Evo-style colors (dark theme)
    COLORS = {
        "bg": "#0d0f12",           # Very dark background
        "bg_hover": "#1a1d24",     # Hover background
        "bg_active": "#1f2937",    # Active item
        "text": "#9ca3af",         # Gray text
        "text_hover": "#e5e7eb",   # Lighter hover text
        "text_active": "#ffffff",  # Active text
        "accent": "#8b5cf6",       # PC Workman violet accent
        "accent_icon": "#7c3aed",  # Accent icon color (violet)
        "separator": "#1f2937",    # Separator
        "subitem_bg": "#0d0f12",   # Subcategory background
        "bg_expanded": "#2a0f18",  # Bordeaux while a category is expanded
        "text_primary": "#e5e7eb", # My PC, the main button (2026-11-20)
    }

    def __init__(self, parent, width=180, on_navigate=None):
        """
        Args:
            parent: Tkinter parent widget
            width: Sidebar width (default: 180px)
            on_navigate: Navigation callback (page_id, subpage_id)
        """
        self.parent = parent
        self.width = width
        self.on_navigate = on_navigate
        self.active_item = "dashboard"  # Default active page
        self.expanded_categories = set()  # Expanded categories
        self.item_widgets = {}  # Widget references
        self.logo_image = None  # Logo image reference

        # Auto-hide state
        self._auto_hide       = False
        self._auto_hide_delay = 3000   # ms before collapsing
        self._collapse_timer  = None
        self._collapsed       = False

        # Main sidebar frame
        self.frame = tk.Frame(
            parent,
            bg=self.COLORS["bg"],
            width=width
        )
        self.frame.pack_propagate(False)

        # Build content
        self._build_logo()
        self._build_separator()
        self._build_back_row()
        self._build_navigation()
        self._build_bottom_section()

        # Register for live language changes
        register_on_change(self.rebuild_nav)

    def _build_logo(self):
        """Build top logo section."""
        logo_frame = tk.Frame(self.frame, bg=self.COLORS["bg"], height=60, cursor="hand2")
        logo_frame.pack(fill="x", pady=(15, 10))
        logo_frame.pack_propagate(False)

        logo_container = tk.Frame(logo_frame, bg=self.COLORS["bg"], cursor="hand2")
        logo_container.pack(pady=10, padx=15, anchor="w")

        icon_lbl = tk.Label(
            logo_container,
            text="◈",
            font=(_BODY, 18),
            bg=self.COLORS["bg"],
            fg=self.COLORS["accent"],
            cursor="hand2"
        )
        icon_lbl.pack(side="left", padx=(0, 8))

        hck_lbl = tk.Label(
            logo_container,
            text="HCK",
            font=(_FONT_HDR, 15, "bold"),
            bg=self.COLORS["bg"],
            fg="#ffffff",
            cursor="hand2"
        )
        hck_lbl.pack(side="left")

        labs_lbl = tk.Label(
            logo_container,
            text="_Labs",
            font=(_BODY, 10),
            bg=self.COLORS["bg"],
            fg=self.COLORS["text"],
            cursor="hand2"
        )
        labs_lbl.pack(side="left", pady=(3, 0))

        def _go_dashboard(e=None):
            self._set_active("dashboard")
            if self.on_navigate:
                self.on_navigate("dashboard", None)

        for w in [logo_frame, logo_container, icon_lbl, hck_lbl, labs_lbl]:
            w.bind("<Button-1>", _go_dashboard)
        self._logo_container = logo_container
        self._logo_texts = (hck_lbl, labs_lbl)

    def _build_back_row(self):
        """'←  Wróć: Mój PC' under the logo, shown only when there is a place
        to go back to (2026-11-20). The window sets it with set_back()."""
        self._back_cb = None
        self._back_row = tk.Frame(self.frame, bg=self.COLORS["bg"], cursor="hand2")
        self._back_lbl = tk.Label(self._back_row, text="", anchor="w",
                                  font=(_BODY, 8, "bold"), bg=self.COLORS["bg"],
                                  fg=self.COLORS["text"], cursor="hand2", padx=14, pady=4)
        self._back_lbl.pack(fill="x")

        def _enter(e=None):
            self._back_row.config(bg=self.COLORS["bg_hover"])
            self._back_lbl.config(bg=self.COLORS["bg_hover"], fg=self.COLORS["text_hover"])

        def _leave(e=None):
            self._back_row.config(bg=self.COLORS["bg"])
            self._back_lbl.config(bg=self.COLORS["bg"], fg=self.COLORS["text"])

        def _click(e=None):
            if self._back_cb:
                self._back_cb()
        for w in (self._back_row, self._back_lbl):
            w.bind("<Enter>", _enter)
            w.bind("<Leave>", _leave)
            w.bind("<Button-1>", _click)

    def set_back(self, text, callback=None) -> None:
        """Show '←  <text>' (text None hides the row)."""
        try:
            if not text:
                self._back_cb = None
                self._back_row.pack_forget()
                return
            self._back_cb = callback
            self._back_text = "←  " + text
            self._back_lbl.config(text="←" if self._collapsed else self._back_text)
            if not self._back_row.winfo_ismapped():
                self._back_row.pack(fill="x", pady=(0, 6), before=self.nav_container)
        except Exception:
            pass

    def _build_separator(self):
        """Build separator below logo."""
        sep = tk.Frame(self.frame, bg=self.COLORS["separator"], height=1)
        sep.pack(fill="x", padx=12, pady=(0, 10))

    def _nav_structure(self) -> list:
        """Return the navigation tree using translated labels.

        2026-11-20 (Marcin's note): My PC is the main button, at the top.
        Items with subitems are "split": a click on the name opens the page
        (and shows its subitems), the arrow on the right opens or closes
        the list on its own. Monitoring & Learning got "All statistics",
        the Hardware history of CPU, RAM and GPU together."""
        return [
            {
                "id": "my_pc",
                "label": t("nav.my_pc"),
                "icon": "▣",
                "primary": True,
                "split": True,
                "subitems": [
                    ("central",    t("nav.my_pc_central")),
                    ("components", t("nav.my_pc_components", default="Components")),
                    ("sensors",    t("nav.my_pc_sensors")),
                ]
            },
            {
                "id": "dashboard",
                "label": t("nav.dashboard"),
                "icon": "⌂",
                "subitems": None
            },
            {
                "id": "monitoring_alerts",
                "label": t("nav.monitoring"),
                "sub_caption": "CENTER",
                "icon": "◷",
                "split": True,
                "subitems": [
                    ("all_stats",   t("nav.monitoring_all_stats")),
                    ("temperature", t("nav.monitoring_temperature")),
                    ("voltage",     t("nav.monitoring_voltage")),
                    ("alerts",      t("nav.monitoring_alerts")),
                ]
            },
            {
                "id": "process_center",
                "label": t("nav.process_center"),
                "icon": "☰",
                "subitems": None
            },
            {
                "id": "optimization",
                "label": t("nav.optimization"),
                "icon": "⚡",
                "split": True,
                "subitems": [
                    ("center",       t("nav.optimization_center",
                                       default="Optimization Center")),
                    ("startup_mgr",  t("nav.optimization_startup_mgr",
                                       default="Startup Manager")),
                    ("services_mgr", t("nav.optimization_services_mgr",
                                       default="Services Manager")),
                ]
            },
            {
                "id": "fan_control",
                "label": t("nav.fan_control"),
                "icon": "❊",
                "split": True,
                "subitems": [
                    ("fan_dashboard", t("nav.fan_control_dashboard")),
                    ("hw_usage",      t("nav.fan_control_hw_usage",
                                        default="Hardware & Usage")),
                ]
            },
            {
                # OVERCLOCK - Headroom Lab (2026-07). Same word in PL and EN.
                "id": "overclock",
                "label": "OVERCLOCK",
                "sub_caption": "HEADROOM LAB",
                "icon": "▲",
                "subitems": None
            },
            {
                "id": "first_setup",
                "label": t("nav.setup"),
                "icon": "⚙",
                "subitems": None
            },
        ]

    def _build_navigation(self):
        """Build main navigation."""
        # Navigation container
        self.nav_container = tk.Frame(self.frame, bg=self.COLORS["bg"])
        self.nav_container.pack(fill="both", expand=True, padx=0)

        # Build navigation items
        for item in self._nav_structure():
            self._create_nav_item(item)

    def _create_nav_item(self, item):
        """Create a single navigation item (can include subitems)."""
        item_id = item["id"]
        has_subitems = item["subitems"] is not None
        split = has_subitems and item.get("split", False)
        primary = item.get("primary", False)

        # Main item container
        item_frame = tk.Frame(self.nav_container, bg=self.COLORS["bg"])
        item_frame.pack(fill="x")

        # Main button
        btn = tk.Frame(item_frame, bg=self.COLORS["bg"], cursor="hand2")
        btn.pack(fill="x", padx=8, pady=1)

        # Active accent bar (3px, colored only for the active item)
        accent = tk.Frame(btn, bg=self.COLORS["bg"], width=3)
        accent.pack(side="left", fill="y")

        # Inner container with padding
        inner = tk.Frame(btn, bg=self.COLORS["bg"])
        inner.pack(fill="x", padx=10, pady=8)

        # Icon
        icon_label = tk.Label(
            inner,
            text=item["icon"],
            font=(_BODY, 11),
            bg=self.COLORS["bg"],
            fg=self.COLORS["accent"] if primary else self.COLORS["text"],
            width=2
        )
        icon_label.pack(side="left")

        # Expand arrow (if subitems exist). Packed BEFORE the text: pack()
        # gives space in packing order, so a long name packed first would
        # push the arrow out of the row.
        arrow_label = None
        if has_subitems:
            arrow_label = tk.Label(
                inner,
                text="›",
                font=(_BODY, 12),
                bg=self.COLORS["bg"],
                fg=self.COLORS["text"],
                # a separate target on split items: wide enough to hit
                padx=6 if split else 0,
                cursor="hand2",
            )
            arrow_label.pack(side="right")

        # Text (optionally a two-line column: label + tight tiny caption)
        text_col = tk.Frame(inner, bg=self.COLORS["bg"])
        text_col.pack(side="left", padx=(5, 0), fill="x", expand=True)
        text_label = tk.Label(
            text_col,
            text=item["label"],
            font=(_BODY, 10, "bold") if primary else (_BODY, 10),
            bg=self.COLORS["bg"],
            fg=self.COLORS["text_primary"] if primary else self.COLORS["text"],
            anchor="w"
        )
        text_label.pack(anchor="w", fill="x")
        # A name wider than the sidebar wraps onto a second line. It used to
        # be cut mid-letter: "Monitoring & Learı", and in Polish
        # "Konfiguracja i sterc", "Kontrola wentylatoró".
        _wrap_to_width(text_label, text_col)
        caption_label = None
        if item.get("sub_caption"):
            caption_label = tk.Label(
                text_col,
                text=item["sub_caption"],
                font=(_MONO, 8, "bold"),
                bg=self.COLORS["bg"],
                fg=self.COLORS["accent"],
                anchor="w",
                pady=0, bd=0,
            )
            # tight: flush against the bottom of the label above
            caption_label.pack(anchor="w", pady=(0, 0), ipady=0)

        # Subitems container (hidden by default). Children are built LAZILY on
        # first expand (2026-07 perf): ~90 subitem widgets across all collapsed
        # sections used to be created at startup, all invisible. Deferring them
        # cuts the sidebar's share of window init.
        subitems_frame = None
        if has_subitems:
            subitems_frame = tk.Frame(item_frame, bg=self.COLORS["bg"])
            # Deliberately not packed yet; children built by _ensure_subitems.

        # Store references
        self.item_widgets[item_id] = {
            "btn": btn,
            "accent": accent,
            "inner": inner,
            "icon": icon_label,
            "text": text_label,
            "text_col": text_col,
            "caption": caption_label,
            "arrow": arrow_label,
            "subitems_frame": subitems_frame,
            "has_subitems": has_subitems,
            "split": split,
            "primary": primary,
            "subitems_spec": item["subitems"] if has_subitems else None,
            "subitems_built": False,
        }

        # Event handlers
        def on_click(e, iid=item_id):
            self._handle_item_click(iid)

        def on_enter(e, iid=item_id):
            self._handle_item_hover(iid, True)

        def on_leave(e, iid=item_id):
            self._handle_item_hover(iid, False)

        # Bind events to all item widgets
        extra = [w for w in (text_col, caption_label) if w is not None]
        for widget in [btn, inner, icon_label, text_label] + extra:
            widget.bind("<Button-1>", on_click)
            widget.bind("<Enter>", on_enter)
            widget.bind("<Leave>", on_leave)

        if arrow_label:
            if split:
                # the arrow only opens or closes the list
                arrow_label.bind("<Button-1>",
                                 lambda e=None, iid=item_id: self._toggle_category(iid))
            else:
                arrow_label.bind("<Button-1>", on_click)
            arrow_label.bind("<Enter>", on_enter)
            arrow_label.bind("<Leave>", on_leave)

    def _ensure_subitems(self, item_id):
        """Build a category's subitems on demand, once. They are invisible
        until the section expands, so there is no reason to create them for
        every collapsed section at startup (lazy build, 2026-07 perf)."""
        w = self.item_widgets.get(item_id)
        if not w or not w.get("has_subitems") or w.get("subitems_built"):
            return
        frame = w.get("subitems_frame")
        if frame is None:
            return
        for sub_id, sub_label in (w.get("subitems_spec") or []):
            self._create_subitem(frame, item_id, sub_id, sub_label)
        w["subitems_built"] = True

    def _create_subitem(self, parent, parent_id, sub_id, label):
        """Create a subcategory item."""
        full_id = f"{parent_id}.{sub_id}"

        btn = tk.Frame(parent, bg=self.COLORS["bg"], cursor="hand2")
        btn.pack(fill="x", padx=8, pady=1)

        accent = tk.Frame(btn, bg=self.COLORS["bg"], width=3)
        accent.pack(side="left", fill="y")

        inner = tk.Frame(btn, bg=self.COLORS["bg"])
        inner.pack(fill="x", padx=(27, 10), pady=6)  # Increased left padding

        # Subitem label
        text_label = tk.Label(
            inner,
            text=label,
            font=(_BODY, 9),
            bg=self.COLORS["bg"],
            fg=self.COLORS["text"],
            anchor="w"
        )
        text_label.pack(side="left", fill="x", expand=True)

        # Store references
        self.item_widgets[full_id] = {
            "btn": btn,
            "accent": accent,
            "inner": inner,
            "text": text_label,
            "is_subitem": True
        }

        # Event handlers
        def on_click(e, fid=full_id):
            self._handle_subitem_click(fid)

        def on_enter(e, fid=full_id):
            self._handle_subitem_hover(fid, True)

        def on_leave(e, fid=full_id):
            self._handle_subitem_hover(fid, False)

        for widget in [btn, inner, text_label]:
            widget.bind("<Button-1>", on_click)
            widget.bind("<Enter>", on_enter)
            widget.bind("<Leave>", on_leave)

    def _handle_item_click(self, item_id):
        """Handle top-level navigation item click."""
        widgets = self.item_widgets.get(item_id)
        if not widgets:
            return

        if widgets.get("split"):
            # the name opens the page and shows what is under it
            self._expand_category(item_id)
            self._set_active(item_id)
            if self.on_navigate:
                self.on_navigate(item_id, None)
        elif widgets["has_subitems"]:
            self._toggle_category(item_id)
        else:
            # Navigate to page
            self._set_active(item_id)
            if self.on_navigate:
                self.on_navigate(item_id, None)

    def _toggle_category(self, item_id):
        if item_id in self.expanded_categories:
            self._collapse_category(item_id)
        else:
            self._expand_category(item_id)

    def _handle_subitem_click(self, full_id):
        """Handle subitem click."""
        parts = full_id.split(".")
        parent_id = parts[0]
        sub_id = parts[1] if len(parts) > 1 else None

        self._set_active(full_id)
        if self.on_navigate:
            self.on_navigate(parent_id, sub_id)

    def _paint_item(self, item_id, bg, fg=None):
        """Recolor every widget of a top-level item (bg + optional fg)."""
        w = self.item_widgets.get(item_id)
        if not w:
            return
        for key in ("btn", "inner", "text", "text_col", "icon", "arrow"):
            if w.get(key):
                w[key].config(bg=bg)
        if fg:
            w["text"].config(fg=fg)
            if w.get("icon"):
                w["icon"].config(fg=fg)
            if w.get("arrow"):
                w["arrow"].config(fg=fg)
        if w.get("caption"):
            w["caption"].config(bg=bg)   # caption keeps its accent fg

    def _expand_category(self, item_id):
        """Expand category, auto-collapsing any other currently-open section."""
        # Collapse all other expanded categories first
        for other_id in list(self.expanded_categories):
            if other_id != item_id:
                self._collapse_category(other_id)

        widgets = self.item_widgets.get(item_id)
        if not widgets or not widgets["subitems_frame"]:
            return

        self._ensure_subitems(item_id)     # lazy build on first expand
        self.expanded_categories.add(item_id)
        widgets["subitems_frame"].pack(fill="x")

        # Bordeaux highlight while expanded (cleared on collapse)
        self._paint_item(item_id, self.COLORS["bg_expanded"],
                         self.COLORS["text_hover"])

        # Rotate arrow
        if widgets["arrow"]:
            widgets["arrow"].config(text="⌄")

    def _collapse_category(self, item_id):
        """Collapse category."""
        widgets = self.item_widgets.get(item_id)
        if not widgets or not widgets["subitems_frame"]:
            return

        self.expanded_categories.discard(item_id)
        widgets["subitems_frame"].pack_forget()
        self._paint_item(item_id, self.COLORS["bg"], self.COLORS["text"])

        # Restore arrow
        if widgets["arrow"]:
            widgets["arrow"].config(text="›")

    def _set_active(self, item_id):
        """Set active item."""
        # Clear previous active state
        self._clear_active_states()

        self.active_item = item_id

        # A deep-link can target a subitem in a section that was never expanded,
        # so its widgets do not exist yet (lazy build) - build them so the
        # highlight lands.
        if "." in item_id:
            self._ensure_subitems(item_id.split(".", 1)[0])

        # Apply new active state
        widgets = self.item_widgets.get(item_id)
        if widgets:
            bg = self.COLORS["bg_active"]
            fg = self.COLORS["text_active"]

            widgets["btn"].config(bg=bg)
            widgets["inner"].config(bg=bg)
            widgets["text"].config(bg=bg, fg=fg)

            if widgets.get("accent"):
                widgets["accent"].config(bg=self.COLORS["accent"])
            if widgets.get("icon"):
                widgets["icon"].config(bg=bg, fg=self.COLORS["accent"])
            if widgets.get("arrow"):
                widgets["arrow"].config(bg=bg, fg=fg)

    def _clear_active_states(self):
        """Clear all active states."""
        bg = self.COLORS["bg"]
        fg = self.COLORS["text"]

        for item_id, widgets in self.item_widgets.items():
            widgets["btn"].config(bg=bg)
            widgets["inner"].config(bg=bg)
            widgets["text"].config(bg=bg, fg=fg)
            if widgets.get("accent"):
                widgets["accent"].config(bg=bg)

            if widgets.get("icon"):
                widgets["icon"].config(bg=bg, fg=fg)
            if widgets.get("arrow"):
                widgets["arrow"].config(bg=bg, fg=fg)
            if widgets.get("caption"):
                widgets["caption"].config(bg=bg)
            if widgets.get("text_col"):
                widgets["text_col"].config(bg=bg)
            if widgets.get("primary"):
                widgets["text"].config(fg=self.COLORS["text_primary"])
                widgets["icon"].config(fg=self.COLORS["accent"])

        # expanded categories keep their bordeaux highlight
        for item_id in self.expanded_categories:
            self._paint_item(item_id, self.COLORS["bg_expanded"],
                             self.COLORS["text_hover"])

    def _handle_item_hover(self, item_id, entering):
        """Handle hover on top-level item."""
        if item_id == self.active_item:
            return  # Keep active item styling unchanged

        widgets = self.item_widgets.get(item_id)
        if not widgets:
            return

        expanded = item_id in self.expanded_categories
        if entering:
            bg = self.COLORS["bg_hover"]
            fg = self.COLORS["text_hover"]
        elif expanded:
            bg = self.COLORS["bg_expanded"]
            fg = self.COLORS["text_hover"]
        else:
            bg = self.COLORS["bg"]
            fg = self.COLORS["text"]

        self._paint_item(item_id, bg, fg)
        if widgets.get("icon") and entering:
            widgets["icon"].config(fg=self.COLORS["accent_icon"])

    def _handle_subitem_hover(self, full_id, entering):
        """Handle hover on subitem."""
        if full_id == self.active_item:
            return

        widgets = self.item_widgets.get(full_id)
        if not widgets:
            return

        if entering:
            bg = self.COLORS["bg_hover"]
            fg = self.COLORS["text_hover"]
        else:
            bg = self.COLORS["bg"]
            fg = self.COLORS["text"]

        widgets["btn"].config(bg=bg)
        widgets["inner"].config(bg=bg)
        widgets["text"].config(bg=bg, fg=fg)

    def _build_bottom_section(self):
        """Build bottom sidebar section - Settings only (Pinned removed)."""
        # Separator
        sep = tk.Frame(self.frame, bg=self.COLORS["separator"], height=1)
        sep.pack(fill="x", padx=12, pady=10, side="bottom")

        # Bottom items container
        bottom = tk.Frame(self.frame, bg=self.COLORS["bg"])
        bottom.pack(fill="x", side="bottom", pady=(0, 15))

        # Settings (only item at the bottom)
        self._create_bottom_item(bottom, "settings", "⚙", t("nav.settings"))

    def _create_bottom_item(self, parent, item_id, icon, label):
        """Create an item in bottom section."""
        btn = tk.Frame(parent, bg=self.COLORS["bg"], cursor="hand2")
        btn.pack(fill="x", padx=8, pady=1)

        inner = tk.Frame(btn, bg=self.COLORS["bg"])
        inner.pack(fill="x", padx=10, pady=8)

        icon_label = tk.Label(
            inner,
            text=icon,
            font=(_BODY, 11),
            bg=self.COLORS["bg"],
            fg=self.COLORS["text"],
            width=2
        )
        icon_label.pack(side="left")

        text_label = tk.Label(
            inner,
            text=label,
            font=(_BODY, 10),
            bg=self.COLORS["bg"],
            fg=self.COLORS["text"],
            anchor="w"
        )
        text_label.pack(side="left", padx=(5, 0))

        self.item_widgets[item_id] = {
            "btn": btn,
            "inner": inner,
            "icon": icon_label,
            "text": text_label,
            "has_subitems": False
        }

        def on_click(e, iid=item_id):
            self._set_active(iid)
            if self.on_navigate:
                self.on_navigate(iid, None)

        def on_enter(e, iid=item_id):
            self._handle_item_hover(iid, True)

        def on_leave(e, iid=item_id):
            self._handle_item_hover(iid, False)

        for widget in [btn, inner, icon_label, text_label]:
            widget.bind("<Button-1>", on_click)
            widget.bind("<Enter>", on_enter)
            widget.bind("<Leave>", on_leave)

    def rebuild_nav(self) -> None:
        """
        Destroy and recreate the navigation container with translated labels.
        Called automatically when the active language changes.
        Also rebuilds the bottom section so Settings / Pinned labels update.
        """
        # ── Rebuild main nav ───────────────────────────────────────────────────
        if hasattr(self, "nav_container") and self.nav_container.winfo_exists():
            self.nav_container.destroy()
        self.item_widgets.clear()
        self._build_navigation()

        # ── Rebuild bottom section ─────────────────────────────────────────────
        # The bottom frame is identified by the last two pack slaves with
        # side="bottom".  Simplest approach: find and destroy both the separator
        # and the bottom container, then rebuild.
        slaves = self.frame.pack_slaves()
        # Collect bottom-packed slaves (separator + bottom container)
        for slave in slaves:
            pack_info = slave.pack_info()
            if pack_info.get("side") == "bottom":
                slave.destroy()
        self._build_bottom_section()

        # Restore active state (subitems_frame visibility included)
        if self.active_item:
            # Re-expand parent category if a subitem was active
            if "." in self.active_item:
                parent_id = self.active_item.split(".")[0]
                if parent_id in self.expanded_categories:
                    self._expand_category(parent_id)
            self._set_active(self.active_item)

    def destroy(self) -> None:
        """Clean up language-change callback registration."""
        unregister_on_change(self.rebuild_nav)
        try:
            self.frame.destroy()
        except Exception:
            pass

    def pack(self, **kwargs):
        """Pack sidebar widget."""
        self.frame.pack(**kwargs)

    def place(self, **kwargs):
        """Place sidebar widget."""
        self.frame.place(**kwargs)

    def grid(self, **kwargs):
        """Grid sidebar widget."""
        self.frame.grid(**kwargs)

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
            # Expand category if not already expanded
            if page_id not in self.expanded_categories:
                self._expand_category(page_id)
            self._set_active(full_id)
        else:
            self._set_active(page_id)

    # ── Auto-hide sidebar ─────────────────────────────────────────────────────

    def set_auto_hide(self, enabled: bool, delay_ms: int = 500) -> None:
        """
        Enable / disable mouse-leave auto-collapse.
        Collapses to 48 px icon rail after delay_ms (default 500 ms)
        of the cursor being outside the sidebar frame.
        Activates immediately on enable - no need to switch pages first.
        """
        self._auto_hide       = enabled
        self._auto_hide_delay = delay_ms

        if enabled:
            self.frame.bind("<Leave>", self._on_sidebar_leave)
            self.frame.bind("<Enter>", self._on_sidebar_enter)
            # Immediate effect: check whether cursor is already outside and start timer
            try:
                px = self.frame.winfo_pointerx()
                py = self.frame.winfo_pointery()
                sx = self.frame.winfo_rootx()
                sy = self.frame.winfo_rooty()
                sw = self.frame.winfo_width()
                sh = self.frame.winfo_height()
                if not (sx <= px <= sx + sw and sy <= py <= sy + sh):
                    self._cancel_auto_collapse()
                    self._collapse_timer = self.frame.after(
                        self._auto_hide_delay, self._collapse_sidebar
                    )
            except Exception:
                pass
        else:
            self.frame.unbind("<Leave>")
            self.frame.unbind("<Enter>")
            self._cancel_auto_collapse()
            if self._collapsed:
                self._expand_sidebar()

    def _on_sidebar_leave(self, event) -> None:
        """Fires when pointer leaves the sidebar frame or any child widget."""
        # Verify the cursor actually left the sidebar bounding box
        sx = self.frame.winfo_rootx()
        sy = self.frame.winfo_rooty()
        sw = self.frame.winfo_width()
        sh = self.frame.winfo_height()
        if sx <= event.x_root <= sx + sw and sy <= event.y_root <= sy + sh:
            return  # still inside - child widget boundary noise
        self._cancel_auto_collapse()
        self._collapse_timer = self.frame.after(
            self._auto_hide_delay, self._collapse_sidebar
        )

    def _on_sidebar_enter(self, event) -> None:
        """Fires when pointer enters the sidebar - cancel pending collapse and expand."""
        self._cancel_auto_collapse()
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
        """Icons only at 48 px (2026-11-20). The rail used to keep every
        label and margin at full size and simply clip them: the icons got
        9 px of their 26. Now the texts, arrows and open subitems step
        aside and the margins shrink; expanding puts everything back."""
        for w in getattr(self, "_logo_texts", ()):
            try:
                w.pack_forget() if on else w.pack(side="left")
            except Exception:
                pass
        try:
            self._logo_container.pack_configure(padx=6 if on else 15)
            if not on:
                self._logo_texts[1].pack_configure(pady=(3, 0))
        except Exception:
            pass
        for iid, w in self.item_widgets.items():
            if w.get("is_subitem"):
                continue
            try:
                w["btn"].pack_configure(padx=2 if on else 8)
                w["inner"].pack_configure(padx=(6, 0) if on else 10)
                for key in ("text_col", "arrow"):
                    if w.get(key) is not None:
                        if on:
                            w[key].pack_forget()
                        elif key == "arrow":
                            w[key].pack(side="right", before=w.get("text_col"))
                        else:
                            w[key].pack(side="left", padx=(5, 0), fill="x", expand=True)
                if w.get("text_col") is None and w.get("text") is not None:
                    # bottom items: the label sits straight in "inner"
                    w["text"].pack_forget() if on else w["text"].pack(side="left", padx=(5, 0))
                sub = w.get("subitems_frame")
                if sub is not None:
                    if on:
                        sub.pack_forget()
                    elif iid in self.expanded_categories:
                        sub.pack(fill="x")
            except Exception:
                pass

    def _collapse_sidebar(self) -> None:
        """Shrink sidebar to icon-rail width (48 px)."""
        if not self._auto_hide:
            return
        self._collapsed = True
        self._rail(True)
        try:
            self.frame.config(width=48)
            # the rail is 48 px: only the arrow of "Back: ..." fits
            self._back_lbl.config(text="←")
        except Exception:
            pass

    def _expand_sidebar(self) -> None:
        """Restore sidebar to full width."""
        was = self._collapsed
        self._collapsed = False
        if was:
            self._rail(False)
        try:
            self.frame.config(width=self.width)
            self._back_lbl.config(text=getattr(self, "_back_text", ""))
        except Exception:
            pass
