"""
Feature guide  -  a short LIVE tour of the Optimization Center (2026-11-22)

The same spotlight and card as the general Live Guide (ui/guide/live_guide.py),
one step per feature tile: the page scrolls the tile into view, lights it and
a card says what the feature does, in the interface language, from the
tile's own title, short description and longer note. Started from the
Optimization Center's "Feature guide" button; Esc or ✕ ends it.
"""
from __future__ import annotations

import re


def _short(text: str, n: int = 260) -> str:
    t = re.sub(r"\s+", " ", (text or "")).strip()
    if len(t) <= n:
        return t
    cut = t[:n]
    dot = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return (cut[:dot + 1] if dot > 80 else cut.rstrip() + "…")


def _t(lang, pl, en):
    return en if lang == "en" else pl


def build_steps(cards, lang: str = "pl") -> list:
    """[(widget, step dict)] from TOUR["cards"]: (outer, feature)."""
    out = []
    total = len(cards)
    for i, (w, feat) in enumerate(cards, 1):
        desc = feat.get("desc") or ""
        info = feat.get("info") or ""
        body = desc if not info or info == desc else f"{desc}\n\n{_short(info)}"
        tail = _t(lang, " Kliknij kafelek, żeby go rozwinąć.", " Click the tile to expand it.")
        out.append((w, {"step": i, "accent": feat.get("color") or "#8b5cf6",
                        "title": feat.get("title", ""), "body": body.strip() + ("\n" + tail if i == total else ""),
                        "target_key": f"card:{i - 1}"}))
    return out


def start_feature_tour(app):
    from ui.guide.live_guide import LiveGuide
    from ui.pages.optimization_services import TOUR

    class FeatureTour(LiveGuide):
        def __init__(self, a):
            super().__init__(a)
            self._widgets = []
            self._steps = []
            for w, sd in build_steps(list(TOUR.get("cards") or []), self._lang()):
                self._widgets.append(w)
                self._steps.append(sd)

        def _render_step(self):
            # scroll the tile into view before the spotlight is measured
            try:
                i = int(self._steps[self._step]["target_key"].split(":")[1])
                w, cv = self._widgets[i], TOUR.get("canvas")
                if cv is not None and w.winfo_exists():
                    self._root.update_idletasks()
                    total = max(1, TOUR["grid"].winfo_height())
                    view = cv.winfo_height()
                    y = w.winfo_y()
                    frac = max(0.0, min(1.0, (y - 40) / total))
                    if y + w.winfo_height() > cv.canvasy(0) + view or y < cv.canvasy(0):
                        cv.yview_moveto(frac)
                    self._root.update_idletasks()
            except Exception:
                pass
            super()._render_step()

        def _get_spotlight(self, key):
            if not key.startswith("card:"):
                return super()._get_spotlight(key)
            try:
                w = self._widgets[int(key.split(":")[1])]
                P = self.SPOT_PAD - 6
                x1 = w.winfo_rootx() - self._ox - P
                y1 = w.winfo_rooty() - self._oy - P
                x2 = w.winfo_rootx() + w.winfo_width() - self._ox + P
                y2 = w.winfo_rooty() + w.winfo_height() - self._oy + P
                return (max(0, x1), max(0, y1), min(self._ow, x2), min(self._oh, y2))
            except Exception:
                return None

        def _start_finale(self):
            self.close()

    if not TOUR.get("cards"):
        return None
    old = getattr(app, "_feature_tour", None)
    if old is not None:
        try:
            old.close()
        except Exception:
            pass
    ft = FeatureTour(app)
    app._feature_tour = ft
    ft.start()
    return ft
