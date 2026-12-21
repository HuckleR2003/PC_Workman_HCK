"""
Splash Screen for PC Workman HCK
Beautiful animated intro with HCK_Labs logo
"""

from utils.fonts import UI as _FONT_UI, HDR as _FONT_HDR, HEAVY as _FONT_HEAVY, LIGHT as _FONT_LIGHT  # noqa: F401
import tkinter as tk
from tkinter import PhotoImage
import os

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = None
    ImageTk = None

# ── Font system ────────────────────────────────────────────────────────────────
try:
    from utils.fonts import UI as _UIF, MONO as _MONOF
except ImportError:
    _UIF, _MONOF = _FONT_UI, "Consolas"
_HDR  = _FONT_HDR
_BODY = _UIF
_MONO = _MONOF

# Resolve bundled assets through the shared path module so the logo is found
# in the frozen / MSIX build too (sys._MEIPASS). A bare relative path silently
# failed there and dropped the splash to the ugly text fallback.
try:
    from utils.paths import BUNDLE_DIR
except Exception:
    BUNDLE_DIR = os.path.abspath(".")

_BRAND_RED = "#c0182a"   # app bordeaux accent, matches the sidebar / logo


class SplashScreen:
    """Animated splash screen with fade-in and fade-out effects"""

    # Never hold the logo longer than this, whatever the caller does: a
    # loader that hangs must not leave an always-on-top logo on the screen.
    MAX_HOLD_S = 30.0

    def __init__(self, duration=2.5, on_complete=None, release=None):
        """
        Create splash screen with HCK_Labs logo

        Args:
            duration: Total duration in seconds (default 2.5s)
            on_complete: Callback function to call when splash is done
            release: optional threading.Event. When given, the logo stays at
                full opacity until the event is set (and the normal hold time
                has passed), then fades out. This is how the logo covers the
                whole startup now that there is no console window.
        """
        self.duration = duration
        self.on_complete = on_complete
        self.release = release
        self._fade_out_start = None
        self.running = True

        # Create window
        self.root = tk.Tk()
        # The first tk.Tk() of the process decides the icon Windows shows for
        # every later window: set it here, or the taskbar shows Tk's feather
        # (2026-12-07, utils/app_icon.py).
        try:
            from utils.app_icon import apply as _apply_icon
            _apply_icon(self.root)
        except Exception:
            pass
        self.root.overrideredirect(True)  # No window decorations
        self.root.attributes('-topmost', True)  # Always on top

        # Get screen dimensions
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()

        # Window size (logo will be scaled to fit)
        window_width = 500
        window_height = 500

        # Center window
        x = (screen_width - window_width) // 2
        y = (screen_height - window_height) // 2

        self.root.geometry(f"{window_width}x{window_height}+{x}+{y}")

        # Dark background
        self.root.configure(bg="#000000")

        # Start with alpha = 0 (fully transparent)
        self.root.attributes('-alpha', 0.0)

        # Load and display logo
        self._load_logo()

        # Animation parameters
        self.fade_in_duration = 0.8  # 0.8s fade in
        self.hold_duration = 0.9     # 0.9s hold at full opacity
        self.fade_out_duration = 0.8  # 0.8s fade out

        self.start_time = None
        self.current_alpha = 0.0

        # Start animation after window is ready
        self.root.after(50, self._start_animation)

    def _load_logo(self):
        """Draw the branded splash: a red accent bar top and bottom, the PC
        Workman brand mark (app_icon.png) in the middle. Resolved via BUNDLE_DIR
        so it shows in the frozen / MSIX build, not just in dev."""
        # Red brand bars, top and bottom edges
        tk.Frame(self.root, bg=_BRAND_RED, height=8).pack(fill="x", side="top")
        tk.Frame(self.root, bg=_BRAND_RED, height=8).pack(fill="x", side="bottom")

        mid = tk.Frame(self.root, bg="#000000")
        mid.pack(expand=True, fill="both")

        logo_path = os.path.join(BUNDLE_DIR, "data", "icons", "app_icon.png")
        if os.path.exists(logo_path):
            try:
                if Image and ImageTk:
                    img = Image.open(logo_path)
                    img.thumbnail((440, 440), Image.Resampling.LANCZOS)
                    self.logo_image = ImageTk.PhotoImage(img)
                else:
                    self.logo_image = PhotoImage(file=logo_path)
                tk.Label(mid, image=self.logo_image, bg="#000000").pack(expand=True)
                return
            except Exception as e:
                print(f"[Splash] Error loading logo: {e}")

        # On-brand text fallback (never the bare purple word again)
        tk.Label(mid, text="PC Workman", font=(_HDR, 40, "bold"),
                 bg="#000000", fg="#ffffff").pack(expand=True, pady=(90, 0))
        tk.Label(mid, text="HCK_Labs", font=(_BODY, 20),
                 bg="#000000", fg="#22d3ee").pack(pady=(0, 90))

    def _start_animation(self):
        """Start the fade animation"""
        import time
        self.start_time = time.time()
        self._animate()

    def _animate(self):
        """Animate alpha (fade in -> hold -> fade out)"""
        if not self.running:
            return

        import time
        elapsed = time.time() - self.start_time

        hold_end = self.fade_in_duration + self.hold_duration
        if self._fade_out_start is None and elapsed >= hold_end:
            released = self.release is None or self.release.is_set()
            if released or elapsed >= hold_end + self.MAX_HOLD_S:
                self._fade_out_start = elapsed

        if elapsed < self.fade_in_duration:
            # FADE IN (0.0 -> 1.0)
            progress = elapsed / self.fade_in_duration
            self.current_alpha = self._ease_out(progress)

        elif self._fade_out_start is None:
            # HOLD (1.0) - until the hold time has passed and, when a release
            # event was given, until the caller says loading is finished
            self.current_alpha = 1.0

        elif elapsed < self._fade_out_start + self.fade_out_duration:
            # FADE OUT (1.0 -> 0.0)
            fade_out_elapsed = elapsed - self._fade_out_start
            progress = fade_out_elapsed / self.fade_out_duration
            self.current_alpha = 1.0 - self._ease_in(progress)

        else:
            # DONE - close splash
            self.running = False
            self.root.destroy()
            if self.on_complete:
                self.on_complete()
            return

        # Update window alpha
        self.root.attributes('-alpha', self.current_alpha)

        # Continue animation (60 FPS)
        self.root.after(16, self._animate)

    def _ease_out(self, t):
        """Ease-out cubic for smooth fade-in"""
        return 1 - pow(1 - t, 3)

    def _ease_in(self, t):
        """Ease-in cubic for smooth fade-out"""
        return pow(t, 3)

    def show(self):
        """Show splash screen and block until done"""
        self.root.mainloop()


def show_splash(duration=2.5, on_complete=None, release=None):
    """
    Convenience function to show splash screen

    Args:
        duration: Duration in seconds
        on_complete: Callback when done
        release: optional threading.Event, see SplashScreen
    """
    splash = SplashScreen(duration=duration, on_complete=on_complete,
                          release=release)
    splash.show()


if __name__ == "__main__":
    # Test splash screen
    def done():
        print("Splash screen done!")

    show_splash(duration=2.5, on_complete=done)
