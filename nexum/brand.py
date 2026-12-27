"""NEXUM's icon and logo, made by tools/make_brand.py from brand/NexumLogo.png."""
import logging
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

log = logging.getLogger("vj.brand")
NAME = "NEXUM"
_FILE = Path(__file__).resolve().parent / "assets" / "brand.npz"


@lru_cache(maxsize=1)
def assets():
    """{name: array}: icon16 ... icon256 (RGBA), mark and logo (alpha). Empty if missing."""
    try:
        with np.load(_FILE) as z:
            return {k: z[k] for k in z.files}
    except Exception:
        log.exception("brand assets missing")
        return {}


@lru_cache(maxsize=1)
def _icons():
    a = assets()
    return [(int(a[k].shape[1]), int(a[k].shape[0]), a[k].tolist()) for k in ("icon16", "icon32", "icon48", "icon64", "icon128")
            if k in a]


def set_icon(glfw, window):
    """Title bar and taskbar icon (the .exe carries its own for Explorer)."""
    try:
        if _icons():
            glfw.set_window_icon(window, len(_icons()), _icons())
    except Exception:                  # Wayland and macOS refuse window icons
        log.debug("no window icon", exc_info=True)


def claim_taskbar():
    """Windows groups taskbar buttons by program: without this, running from
    source shows the Python icon and groups NEXUM with any other Python window."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("NEXUM.Visuals")
        except Exception:
            pass
