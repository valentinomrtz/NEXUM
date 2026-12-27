"""Keyboard map. One table drives the keys and the on-screen sheet."""
import glfw as g
from imgui_bundle import imgui

from ..genres import GENRES

DIGITS = [g.KEY_1, g.KEY_2, g.KEY_3, g.KEY_4, g.KEY_5, g.KEY_6, g.KEY_7, g.KEY_8, g.KEY_9, g.KEY_0]
FX_KEYS = ((g.KEY_Z, "Z"), (g.KEY_X, "X"), (g.KEY_C, "C"), (g.KEY_V, "V"), (g.KEY_N, "N"))    # momentary FX, in order
PRESET_KEYS = ((g.KEY_Q, "Q"), (g.KEY_W, "W"), (g.KEY_E, "E"), (g.KEY_R, "R"))
ACTIONS = {                                    # key: (control id, key name)
    g.KEY_SPACE: ("tap", "space"), g.KEY_BACKSPACE: ("resync", "backspace"), g.KEY_ENTER: ("next", "enter"),
    g.KEY_KP_ENTER: ("next", "enter"), g.KEY_A: ("autopilot", "A"), g.KEY_H: ("hold", "H"), g.KEY_B: ("blackout", "B"),
    g.KEY_G: ("freeze", "G"), g.KEY_P: ("panic", "P"), g.KEY_T: ("transition.next", "T"), g.KEY_K: ("palette.prev", "K"),
    g.KEY_L: ("palette.next", "L"), g.KEY_F: ("output", "F"), g.KEY_M: ("projector", "M"),
    g.KEY_O: ("grid", "O"), g.KEY_LEFT: ("nudge.minus", "\uf060"), g.KEY_RIGHT: ("nudge.plus", "\uf061"),
}
GENRE_KEYS = {g.KEY_F1 + i: "genre." + k for i, k in enumerate(GENRES)}

# The sheet: (title, ((keys, string key), ...))
SHEET = (
    ("keys_scenes", (("1 … 9  0", "key_scenes"), ("{shift} + 1 … 0", "key_scenes"), ("F1 … F8", "key_genres"),
                     ("Q  W  E  R", "key_presets"), ("Ctrl + S", "look_save"), ("K  /  L", "palette_next"), ("T", "transition_next"))),
    ("keys_play", (("{enter}", "tip_next"), ("A", "autopilot"), ("H", "hold"), ("{space}", "tap"), ("{backspace}", "resync"),
                   ("\uf060  \uf061", "key_nudge"), ("Z  X  C  V  N", "key_fx"), ("S", "source"), ("+  /  −", "key_tone"))),
    ("keys_output", (("F", "output"), ("B", "blackout"), ("G", "freeze"), ("P", "panic"), ("\uf062  \uf063", "key_master"),
                     ("F11", "key_window_full"), ("M", "projector_mode"), ("O", "test_grid"), ("Esc", "key_close"), ("F12", "help"), ("Ctrl + Q", "quit"))),
)
PLUS = (g.KEY_EQUAL, g.KEY_KP_ADD, g.KEY_RIGHT_BRACKET)        # where + and - are on US and Spanish keyboards
MINUS = (g.KEY_MINUS, g.KEY_KP_SUBTRACT, g.KEY_SLASH)
REPEAT = (g.KEY_BACKSPACE, g.KEY_LEFT, g.KEY_RIGHT, g.KEY_UP, g.KEY_DOWN, *PLUS, *MINUS)
_held = {}


def handle(ui, key, action, mods):
    app = ui.app
    if action == g.RELEASE:
        c = _held.pop(key, None)
        if c:
            c.release()
        return
    if not app.ready or ui.text_input:
        return
    ctrl = mods & (g.MOD_CONTROL | g.MOD_SUPER)
    if ctrl:
        if key == g.KEY_S:
            app.save_look()
        elif key == g.KEY_Q:
            app.running = False
        return
    if mods & g.MOD_ALT:
        return
    page = ui.pages[ui.page]
    if hasattr(page, "key") and page.key(key, mods):
        return
    if key == g.KEY_ESCAPE:
        if app.midi.learning:
            app.midi.learning = None
        elif ui.help:
            ui.help = False
        elif imgui.is_popup_open("", imgui.PopupFlags_.any_popup):
            ui.close_popup = True
        elif app.output.is_open and app.output.fullscreen and app.output.monitor == app.output.home():
            app.output.close()                                     # it is covering this very screen
        elif app.window_fullscreen:
            app.toggle_window_fullscreen()
        elif ui.page != "live":
            ui.page = "live"
        return
    if key == g.KEY_F11:
        app.toggle_window_fullscreen()
        return
    if key == g.KEY_F12:
        ui.help = not ui.help
        return
    if key in DIGITS:
        i = DIGITS.index(key) + (10 if mods & g.MOD_SHIFT else 0)
        if i < len(app.scene_order):
            app.launch(app.scene_order[i])
        return
    if key in (g.KEY_UP, g.KEY_DOWN):
        app.set_master(min(1.0, max(0.0, app.project["master"] + (0.05 if key == g.KEY_UP else -0.05))))
        return
    if key in PLUS or key in MINUS:
        app.set_tone("overall", app.project["audio"]["tone"]["overall"] + (0.1 if key in PLUS else -0.1))
        return
    if key == g.KEY_S:
        ui.page = "live"
        ui.shell.open_sources()
        return
    cid = GENRE_KEYS.get(key) or ACTIONS.get(key, (None,))[0]
    for i, (code, _n) in enumerate(PRESET_KEYS):
        if key == code:
            cid = f"preset.{i + 1}"
    for d, (code, _n) in zip((d for d in app.fx_defs if d.momentary), FX_KEYS):
        if key == code:
            cid = "fx." + d.key
    c = app.controls.get(cid)
    if c is not None and key not in _held:
        c.press()
        if action == g.PRESS:
            _held[key] = c
