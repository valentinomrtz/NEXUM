"""One registry of everything that can be controlled, shared by the UI,
the keyboard and MIDI. A Control has an id that never changes."""
from dataclasses import dataclass
from typing import Callable, Optional

from ..core.fx import FX
from ..core.palette import PALETTES
from ..genres import GENRES
from ..project import LOOK

KNOB, TOGGLE, HOLD, TRIGGER = "knob", "toggle", "hold", "trigger"
LOOK_RANGE = dict(speed=(0.1, 2.5), intensity=(0.0, 1.6), exposure=(0.3, 2.2), contrast=(0.7, 1.6),
                  saturation=(0.0, 2.0), bloom=(0.0, 3.0), aberration=(0.0, 4.0), vignette=(0.0, 1.8), grain=(0.0, 4.0))
TONES = ("overall", "bass", "mid", "high")
SCENE_KNOBS, PRESET_SLOTS, LOOK_SLOTS = 8, 4, 8


@dataclass
class Control:
    id: str
    label: str                          # string key, or literal text
    kind: str
    get: Callable = lambda: 0.0
    set: Callable = lambda v: None
    lo: float = 0.0
    hi: float = 1.0
    default: Optional[float] = None
    amount: Callable = lambda: 1.0      # value a pad gives to a knob/hold control

    @property
    def continuous(self):
        return self.kind == KNOB

    def norm(self):
        return min(1.0, max(0.0, (self.get() - self.lo) / (self.hi - self.lo)))

    def set_norm(self, v):
        self.set(self.lo + (self.hi - self.lo) * min(1.0, max(0.0, v)))

    def press(self, velocity=1.0):
        """A pad, key or click went down."""
        if self.kind == TRIGGER:
            self.set(True)
        elif self.kind == TOGGLE:
            self.set(not self.get())
        else:
            self.set(self.lo if self.kind == KNOB and self.get() > self.lo else self.amount())

    def release(self):
        if self.kind == HOLD:
            self.set(self.lo)


def build(app):
    out = {}

    def add(id_, label, kind, get=lambda: 0.0, set=lambda v: None, **kw):
        out[id_] = Control(id_, label, kind, get, set, **kw)

    def trigger(id_, label, fn, *args):
        add(id_, label, TRIGGER, set=lambda _v: fn(*args))

    p, pilot = app.project, app.pilot
    trigger("tap", "tap", app.audio.tap)
    trigger("resync", "resync", app.audio.resync)
    trigger("nudge.minus", "nudge_minus", app.audio.nudge, -10)
    trigger("nudge.plus", "nudge_plus", app.audio.nudge, 10)
    trigger("next", "next", app.skip)
    trigger("panic", "panic", app.panic)
    trigger("palette.next", "palette_next", app.step_palette, 1)
    trigger("palette.prev", "palette_prev", app.step_palette, -1)
    trigger("transition.next", "transition_next", app.step_transition)
    trigger("look.save", "look_save", app.save_look)
    add("autopilot", "autopilot", TOGGLE, lambda: pilot.enabled, app.set_autopilot)
    add("hold", "hold", TOGGLE, lambda: pilot.hold, app.set_hold)
    add("blackout", "blackout", TOGGLE, lambda: app.blackout, app.set_blackout)
    add("freeze", "freeze", TOGGLE, lambda: app.freeze, app.set_freeze)
    add("output", "output", TOGGLE, lambda: app.output.is_open, lambda v: app.toggle_output())
    add("projector", "projector_mode", TOGGLE, lambda: bool(p["projector"]["enabled"]), app.set_projector)
    add("grid", "test_grid", TOGGLE, lambda: app.output.pattern, app.set_pattern)
    add("master", "master", KNOB, lambda: p["master"], app.set_master, default=1.0)

    for key in TONES:
        add(f"tone.{key}", f"tone_{key}", KNOB, lambda k=key: p["audio"]["tone"][k], lambda v, k=key: app.set_tone(k, v),
            hi=3.0, default=1.0)
    for key, (lo, hi) in LOOK_RANGE.items():
        add(f"look.{key}", key, KNOB, lambda k=key: p["look"][k], lambda v, k=key: app.set_look(k, v), lo=lo, hi=hi,
            default=LOOK[key])
    for i in range(SCENE_KNOBS):            # slot i = the i-th knob of whatever scene is live
        add(f"scene.{i + 1}", f"#{i + 1}", KNOB, lambda n=i: app.knob_norm(n), lambda v, n=i: app.set_knob_norm(n, v))
    for d in FX:
        add(f"fx.{d.key}", d.label, HOLD if d.momentary else KNOB, lambda k=d.key: app.fx_user.get(k, 0.0),
            lambda v, k=d.key: app.set_fx(k, v), default=0.0, amount=lambda k=d.key: app.fx_amount(k))
    for g in GENRES.values():
        trigger(f"genre.{g.key}", g.label, app.set_genre, g.key)
    for i in range(PRESET_SLOTS):
        trigger(f"preset.{i + 1}", f"Preset {i + 1}", app.play_preset, i)
    for i in range(LOOK_SLOTS):
        trigger(f"user.{i + 1}", f"Look {i + 1}", app.recall_look, i)
    for name in app.scene_order:
        trigger(f"clip.{name}", app.engine.classes[name].label, app.launch, name)
    for name in PALETTES:
        trigger(f"palette.{name}", name, app.set_palette, name)
    return out
