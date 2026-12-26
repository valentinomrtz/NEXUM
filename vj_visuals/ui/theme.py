"""Colours, type scale and icons. One accent; everything else is quiet."""
from functools import lru_cache
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
FONT_REGULAR = ASSETS / "fonts" / "Roboto-Regular.ttf"
FONT_BOLD = ASSETS / "fonts" / "Roboto-Bold.ttf"
FONT_ICONS = ASSETS / "fonts" / "FontAwesome6-Solid.otf"
THUMBS = ASSETS / "thumbs"


@lru_cache(None)
def _rgb(hex_):
    return tuple(int(hex_[i:i + 2], 16) for i in (1, 3, 5))


@lru_cache(None)
def _packed(hex_):
    r, g, b = _rgb(hex_)
    return r | g << 8 | b << 16


def rgba(hex_, a=1.0):
    """'#rrggbb' -> packed ABGR for ImGui draw lists."""
    if a >= 1.0:
        return _packed(hex_) | 0xFF000000
    return _packed(hex_) | int(a * 255 + 0.5) << 24 if a > 0 else _packed(hex_)


@lru_cache(8192)
def _mix(a, b, t):
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t / 64) for x, y in zip(_rgb(a), _rgb(b)))


def mix(a, b, t):
    """Blend two '#rrggbb' colours."""
    if t <= 0:
        return a
    return b if t >= 1 else _mix(a, b, round(t * 64))


BG = "#0a0b0d"
PANEL = "#121418"
RAISED = "#1b1e24"
HOVER = "#262a32"
LINE = "#24282f"
TEXT = "#eceef1"
DIM = "#a9b0bc"
MUTED = "#7f8896"
ACCENT = "#c8f04a"
ON_ACCENT = "#10130a"
WARN = "#ffb020"
DANGER = "#ff4d4d"

# type scale (px at 100 %)
XS, SM, MD, LG, XL, HUGE = 12, 13.5, 15, 18, 24, 34

ICONS = dict(
    play="\uf04b", pause="\uf04c", next="\uf051", stop="\uf04d", power="\uf011", display="\ue163", desktop="\uf390",
    mic="\uf130", speaker="\uf028", music="\uf001", wave="\uf83e", warn="\uf071", check="\uf00c", close="\uf00d",
    plus="\uf067", gear="\uf013", help="\uf059", keyboard="\uf11c", sliders="\uf1de", lock="\uf023", unlock="\uf09c",
    snow="\uf2dc", eye_off="\uf070", eye="\uf06e", bolt="\uf0e7", robot="\uf544", rotate="\uf2f1", undo="\uf0e2",
    grid="\uf00a", chevron="\uf078", expand="\uf065", palette="\uf53f", star="\uf005", link="\uf0c1", midi="\uf1e6",
    video="\uf03d", trash="\uf2ed", save="\uf0c7", hand="\uf256", dot="\uf111", shuffle="\uf074", wand="\ue2ca",
    circle="\uf111", up="\uf077", crosshair="\uf05b",
)
