"""The autopilot: a VJ that listens. Pure logic, no GL.

Every frame it gets the AudioFrame and answers with an optional Cue (launch
this now) plus continuous values: fx amounts, tension, knob modulation."""
import math
import random
from dataclasses import dataclass, field
from typing import Optional

from .genres import GENRES, Genre, Preset

BEATS = 4
CAP = {"strobe": 0.6, "trails": 0.6}       # comfort limits for anything automatic


@dataclass(frozen=True)
class SceneInfo:
    name: str
    category: str = "Abstract"
    energy: tuple = (0.0, 1.0)
    palettes: tuple = ()
    params: tuple = ()                 # ((key, lo, hi), ...) that may be modulated

    @classmethod
    def of(cls, scene):
        return cls(scene.name, scene.category, tuple(scene.energy), tuple(scene.palettes),
                   tuple((p.key, p.lo, p.hi) for p in scene.params if p.default > p.lo))   # 0 = a selector, leave it


@dataclass
class Cue:
    scene: Optional[str]               # None = keep the scene
    transition: str = ""
    beats: float = 0.0
    palette: Optional[str] = None
    preset: Optional[Preset] = None
    flash: float = 0.0
    reason: str = ""


@dataclass
class Autopilot:
    scenes: dict                       # {name: SceneInfo}
    genre: Genre = field(default_factory=lambda: GENRES["mix"])
    enabled: bool = True
    hold: bool = False
    bars: int = 0                      # 0 = what the genre says
    palettes: bool = True
    presets: bool = True
    flash: bool = True
    modulate: float = 0.5
    fx_amount: float = 1.0
    exclude: set = field(default_factory=set)
    rng: random.Random = field(default_factory=random.Random)

    def __post_init__(self):
        self.current = self.next = None
        self.next_preset = None
        self.history, self.recent_palettes = [], []
        self.elapsed = 0.0             # bars since the last change
        self.state = "groove"          # silence | breakdown | groove | buildup | drop
        self.tension = 0.0
        self.drop_env = 0.0
        self.fill_env = 0.0
        self._fill_key = None
        self._boundary = self._bar = None
        self._drop_armed, self._since_drop, self._built = True, 1e9, 0.0
        self._bars_quiet = 0.0
        self._t = self.rng.uniform(0, 1000)
        self._palette_age = 0.0

    # -- what the UI shows -------------------------------------------------------
    @property
    def length(self):
        return self.bars or self.genre.bars

    @property
    def progress(self):
        return min(1.0, self.elapsed / self.length)

    # -- choosing ----------------------------------------------------------------
    def pool(self):
        """{scene: weight} for this genre, without excluded or missing scenes."""
        ok = {n: s for n, s in self.scenes.items() if n not in self.exclude}
        w = {n: self.genre.scenes.get(n, 0.0) for n in ok} if self.genre.scenes else dict.fromkeys(ok, 1.0)
        if sum(v > 0 for v in w.values()) < 3:
            w = {n: v or 0.15 for n, v in w.items()}
        return {n: v for n, v in w.items() if v > 0}

    def score(self, name, weight, energy):
        s = self.scenes[name]
        lo, hi = s.energy
        gap = max(lo - energy, energy - hi, 0.0)
        v = weight * max(0.0, 1.0 - gap * 3.5) ** 2
        v *= 1.0 + 0.5 * (1 - abs(energy - (lo + hi) / 2)) * (1.2 - (hi - lo))    # specialists first
        if lo >= 0.45 and energy < lo - 0.05:
            v = 0.0                                       # keep the heavy ones for the heavy moments
        if self.current in self.scenes and self.scenes[self.current].category == s.category:
            v *= 0.6
        return v

    def choose(self, energy):
        pool = {n: w for n, w in self.pool().items() if n != self.current}
        if not pool:
            return None
        memory = min(len(pool) - 1, 5)
        recent = self.history[-memory:] if memory else []
        fresh = {n: w for n, w in pool.items() if n not in recent} or pool
        scores = {n: self.score(n, w, energy) for n, w in fresh.items()}
        if not any(scores.values()):
            scores = {n: self.score(n, w, energy) for n, w in pool.items()}
        if not any(scores.values()):
            scores = {n: 1.0 / (0.1 + abs(sum(self.scenes[n].energy) / 2 - energy)) for n in fresh}
        return self.rng.choices(list(scores), list(scores.values()))[0]

    def _pick_palette(self, name):
        liked = self.scenes[name].palettes
        both = [p for p in self.genre.palettes if p in liked]
        options = both + [p for p in self.genre.palettes if p not in both] or list(liked)
        options = [p for p in options if p not in self.recent_palettes[-2:]] or options
        return self.rng.choices(options, [1 / (1 + i) for i in range(len(options))])[0] if options else None

    def _pick_preset(self, name):
        mine = [p for p in self.genre.presets if p.scene == name]
        return self.rng.choice(mine) if mine and self.presets and self.rng.random() < 0.6 else None

    def prepare(self, energy):
        """Decide (and show) what comes next."""
        self.next = self.choose(energy)
        self.next_preset = self._pick_preset(self.next) if self.next else None

    def queue(self, name, preset=None):
        self.next, self.next_preset = name, preset

    # -- events ------------------------------------------------------------------
    def launched(self, name, palette=None, energy=0.5):
        """Called for every launch, by the user or by us."""
        self.current = name
        self.history = (self.history + [name])[-24:]
        if palette:
            self.recent_palettes = (self.recent_palettes + [palette])[-6:]
        self.elapsed = self._palette_age = 0.0
        self.prepare(energy)

    def cue(self, kind="smooth", energy=0.5, reason="phrase"):
        """Launch the prepared scene now. kind: smooth | long | cut | drop."""
        g = self.genre
        if self.next is None or self.next not in self.scenes or self.next == self.current:
            self.prepare(energy)
        if self.next is None:
            return None
        names, beats = {"smooth": (g.smooth, g.blend), "long": (g.smooth, g.blend * 2),
                        "cut": (g.cut, 1), "drop": (g.drop, 0.5)}[kind]
        preset = self.next_preset
        pal = preset.palette if preset else self._pick_palette(self.next)
        return Cue(self.next, self.rng.choice(names), beats, pal if self.palettes else None, preset,
                   flash=g.flash if kind == "drop" and self.flash else 0.0, reason=reason)

    # -- per frame ---------------------------------------------------------------
    def update(self, a):
        """Advance with an AudioFrame. Returns a Cue or None."""
        dt = min(a.dt, 0.25)
        self._t += dt
        bpm = a.bpm if 40 < a.bpm < 240 else 120.0
        d_bars = dt * bpm / 60 / BEATS
        self.elapsed += d_bars
        self._palette_age += d_bars
        self._since_drop += d_bars
        self._envelopes(a, dt, bpm)
        new_bar = self._bar is not None and a.bar_phase < self._bar - 0.5
        self._bar = a.bar_phase
        dropped = self._detect_drop(a)
        self.state = self._classify(a, d_bars)

        unit = min(self.length, 16) / 16
        idx = int(min(a.phrase_phase, 0.99999) / unit)
        last, self._boundary = self._boundary, (idx, a.phrase_phase)
        boundary = last is not None and (idx != last[0] or a.phrase_phase < last[1] - 0.5)
        if new_bar:
            self._maybe_fill(a)
        if not self.enabled:
            return None
        if self.next is None:
            self.prepare(a.energy)
        if self.hold:
            return self._rotate_palette(a) if new_bar else None

        if dropped and self.elapsed > 1:
            if self.next is None or self.scenes.get(self.next) is None or self.scenes[self.next].energy[1] < 0.75:
                self.prepare(1.0)
            return self.cue("drop", 1.0, "drop")
        if self.state == "buildup" and self.elapsed < self.length * 2:
            return None                                    # never spend the change before the drop
        if boundary and self.elapsed >= self.length * 0.6:
            return self._phrase_change(a)
        if new_bar and self._mismatch(a) and self.elapsed >= 8:
            self.prepare(a.energy)
            return self.cue("long", a.energy, "breakdown")
        return self._rotate_palette(a) if new_bar else None

    def _phrase_change(self, a):
        if self.next and self.score(self.next, 1.0, a.energy) < 0.15 and self.next_preset is None:
            self.prepare(a.energy)
        if self.state in ("breakdown", "silence"):
            return self.cue("long", a.energy)
        hard = self.state == "drop" or (a.energy > 0.75 and self.rng.random() < self.genre.cut_chance)
        return self.cue("cut" if hard else "smooth", a.energy)

    def _mismatch(self, a):
        s = self.scenes.get(self.current)
        return s is not None and self.state == "breakdown" and self._bars_quiet >= 2 and s.energy[0] > a.energy + 0.12

    def _rotate_palette(self, a):
        """Long stays on one scene still get new colours."""
        s = self.scenes.get(self.current)
        if s is None or not self.palettes or self._palette_age < 16 or a.phrase_phase > 0.07:
            return None
        self._palette_age = 0.0
        pal = self._pick_palette(self.current)
        self.recent_palettes = (self.recent_palettes + [pal])[-6:]
        return Cue(None, palette=pal, reason="palette") if pal else None

    # -- structure ----------------------------------------------------------------
    def _detect_drop(self, a):
        if a.buildup > 0.4 and self._built < 0.4 and self._drop_armed:
            if self.enabled and not self.hold:
                self.prepare(1.0)                          # reserve something heavy
        self._built = max(self._built * 0.995, a.buildup)
        if a.drop < 0.25:
            self._drop_armed = True
        elif a.drop > 0.6 and self._drop_armed and self._since_drop > 4:
            self._drop_armed, self._since_drop, self._built = False, 0.0, 0.0
            self.drop_env = 1.0
            return True
        return False

    def _classify(self, a, d_bars):
        self._bars_quiet = self._bars_quiet + d_bars if a.energy < 0.38 else 0.0
        if not a.signal:
            return "silence"
        if self._since_drop < 4:
            return "drop"
        if a.buildup > 0.35:
            return "buildup"
        return "breakdown" if self._bars_quiet > 0.5 else "groove"

    def _envelopes(self, a, dt, bpm):
        rate = 2.5 if a.buildup > self.tension else 14.0
        self.tension += (min(1.0, a.buildup) - self.tension) * (1 - math.exp(-rate * dt))
        beat = 60 / bpm
        self.drop_env *= math.exp(-dt / (beat * 4))
        self.fill_env = max(0.0, self.fill_env - dt / (beat * 2))

    def _maybe_fill(self, a):
        """A short accent on the last bar of every 8, sometimes."""
        bar = int(a.phrase_phase * 16 + 0.5) % 16
        if self.state == "groove" and bar % 8 == 7 and self.genre.fill_fx and self.rng.random() < self.genre.fills:
            self._fill_key = self.rng.choice(sorted(self.genre.fill_fx))
            self.fill_env = 1.0

    # -- continuous outputs ---------------------------------------------------------
    def fx(self):
        """{fx key: 0..1} the autopilot wants right now."""
        if not self.enabled or self.fx_amount <= 0:
            return {}
        g, out = self.genre, dict(self.genre.base_fx)
        for table, k in ((g.build_fx, self.tension ** 1.5), (g.drop_fx, self.drop_env)):
            for key, v in table.items():
                out[key] = max(out.get(key, 0.0), v * k)
        if self.fill_env > 0 and self._fill_key in g.fill_fx:      # the genre may have changed meanwhile
            out[self._fill_key] = max(out.get(self._fill_key, 0.0), g.fill_fx[self._fill_key] * self.fill_env)
        return {k: min(CAP.get(k, 1.0), v * self.fx_amount) for k, v in out.items() if v > 0.004}

    def modulated(self, name, base):
        """Slowly breathing scene knobs around the user's values."""
        s = self.scenes.get(name)
        if s is None or not self.enabled or self.modulate <= 0:
            return dict(base)
        out = dict(base)
        for i, (key, lo, hi) in enumerate(s.params):
            v = base.get(key, lo)
            f = 1 / (23 + 9.7 * i)
            wave = 0.6 * math.sin(math.tau * f * self._t + i * 2.1) + 0.4 * math.sin(math.tau * f * 0.37 * self._t + i)
            depth = 0.3 * self.modulate * (hi - lo) * (0.7 + 0.3 * self.genre.motion)
            out[key] = min(hi, max(lo, v + wave * depth))
        return out
