"""Live FX rack: a fixed chain of HDR full-screen effects, each with one knob.

    rack.set("kaleido", 0.6)      # 0..1, smoothed so MIDI knobs never step
    rack.sync["rgb"] = True       # the amount pumps with the kick

An effect at 0 is skipped entirely: it costs nothing and changes nothing.
"""
import math
from dataclasses import dataclass

import moderngl


@dataclass(frozen=True)
class FxDef:
    key: str
    label: str
    group: str               # Space | Light | Colour | Glitch | Time
    hint: str
    momentary: bool = False  # best played as a hold button / pad


# In processing order: time, geometry, light, corruption, colour, display, flashes.
FX = (
    FxDef("stutter", "Beat repeat", "Time", "Loops 1/2, 1/4, 1/8 of each beat; full = freeze", True),
    FxDef("mirror", "Mirror", "Space", "Half = left/right mirror, full = four ways"),
    FxDef("kaleido", "Kaleidoscope", "Space", "Opens from the centre, more wedges as it rises"),
    FxDef("tunnel", "Tunnel", "Space", "Endless zoom through copies of the picture"),
    FxDef("liquid", "Liquid", "Space", "Refraction through moving liquid, a ring on each kick"),
    FxDef("neon", "Neon outline", "Light", "Glowing edges, the picture fades behind"),
    FxDef("trails", "Trails", "Time", "Light trails that zoom, turn and drift in hue"),
    FxDef("punch", "Zoom punch", "Space", "Zoom and radial blur on every kick", True),
    FxDef("glitch", "Glitch", "Glitch", "Slices and frozen blocks, hardest on snares", True),
    FxDef("sort", "Pixel melt", "Glitch", "Bright pixels run down in strands"),
    FxDef("mosaic", "Glass mosaic", "Glitch", "Hexagonal glass tiles that grow"),
    FxDef("hue", "Hue", "Colour", "Turns every colour round the wheel"),
    FxDef("duotone", "Duotone", "Colour", "Repaints everything with the palette"),
    FxDef("solar", "Solarize", "Colour", "Posterised bands with folded highlights"),
    FxDef("dots", "LED dots", "Glitch", "Turns the picture into an LED wall"),
    FxDef("streaks", "Light streaks", "Light", "Wide anamorphic flares on the highlights"),
    FxDef("rgb", "RGB split", "Glitch", "Spectral dispersion, wider on kicks"),
    FxDef("crt", "CRT", "Glitch", "Curved tube with scanlines and phosphor"),
    FxDef("invert", "Invert flash", "Colour", "Negative flash on the beat", True),
    FxDef("strobe", "Strobe", "Light", "Beat flash, limited to 3 per second", True),
)

_TAU = 0.028                 # knob smoothing: 95 % there in ~80 ms
_WEDGES = (4, 6, 8, 10, 12)
_LOOPS = ((0.36, 2), (0.68, 4), (0.96, 8))   # knob below x: repeat 1/n of a beat
_FRAMES = 12                 # frames kept by the beat repeat

# Photosensitive safety: guidelines (WCAG 2.3.1, Ofcom) ask for no more than three
# full-field flashes in any second. Strobe and invert share this one gate, so
# together they also stay under it. Do not lower it.
MIN_FLASH_GAP = 0.34


class FxRack:
    def __init__(self, gfx, size):
        self.gfx = gfx
        self.values = {d.key: 0.0 for d in FX}      # knob positions
        self.sync = {d.key: False for d in FX}
        self._amt = dict(self.values)               # smoothed
        self._pass = {d.key: gfx.fullscreen(f"fx/{d.key}.frag") for d in FX}
        for name in ("streaks_blur", "store"):
            self._pass[name] = gfx.fullscreen(f"fx/{name}.frag")
        self._t = {}
        self._active = set()                        # effects that ran last frame
        self._clock = 0.0
        self._last_flash, self._flash = -1.0, 0.0
        self._last_beat = None
        self._seed, self._seed_at = 1.0, 0.0
        self._wedge = [_WEDGES[0], _WEDGES[0], 0.0]
        self._loop = dict(n=0, start=0.0, frames=[], frozen=False)
        self.resize(size)

    # -- knobs ---------------------------------------------------------------
    def set(self, key, amount):
        if key in self.values:
            self.values[key] = min(1.0, max(0.0, float(amount)))

    def get(self, key):
        return self.values.get(key, 0.0)

    def clear(self):
        """All effects off (they fade in ~80 ms)."""
        for k in self.values:
            self.values[k] = 0.0

    # -- targets, created on first use -----------------------------------------
    def resize(self, size):
        for t in self._t.values():
            t.release()
        self._t.clear()
        self._active.clear()
        self.size = (max(1, int(size[0])), max(1, int(size[1])))

    def _target(self, name, size=None):
        if name not in self._t:
            self._t[name] = self.gfx.target(size or self.size)
        return self._t[name]

    def _next(self, cur):
        """A scratch target that is not the one being read."""
        a = self._target("a")
        return self._target("b") if cur is a else a

    # -- per frame ---------------------------------------------------------------
    def apply(self, src, audio):
        """src: Target with HDR colour. Returns the Target to use instead
        (src itself when nothing is on)."""
        dt = min(0.1, max(0.0, audio.dt))
        self._clock += dt
        k = 1.0 - math.exp(-dt / _TAU)
        running = []
        for d in FX:
            goal, v = self.values[d.key], self._amt[d.key]
            v += (goal - v) * k
            if abs(goal - v) < 0.002:
                v = goal
            self._amt[d.key] = v
            if v > 0.0:
                running.append(d.key)
        self._beat_flash(dt, audio)
        self._common = dict(u_aspect=self.size[0] / self.size[1], u_step=max(0.05, dt * 60.0))
        cur = src
        pump = 0.12 + 0.88 * min(1.0, max(0.0, audio.kick))
        for key in running:
            amt = self._amt[key] * (pump if self.sync[key] else 1.0)
            cur = getattr(self, f"_fx_{key}", self._simple)(key, cur, amt, audio)
        self._active = set(running)
        return cur

    def _draw(self, key, dst, amt, uniforms=None, **tex):
        self._pass[key].tex(**tex).run(dst, u_amt=amt, **self._common, **(uniforms or {}))
        return dst

    def _simple(self, key, cur, amt, audio, **uniforms):
        return self._draw(key, self._next(cur), amt, uniforms, u_src=cur)

    def _feedback(self, key, cur, amt, audio, **uniforms):
        """The effect sees its own last output as u_prev."""
        prev, dst = self._target(key + "0"), self._target(key + "1")
        if key not in self._active:                 # just switched on: no ghosts of last time
            self._draw("store", prev, 0.0, u_src=cur)
        self._draw(key, dst, amt, uniforms, u_src=cur, u_prev=prev)
        self._t[key + "0"], self._t[key + "1"] = dst, prev
        return dst

    _fx_trails = _fx_sort = _feedback

    def _beat_flash(self, dt, a):
        beat = a.beat or (self._last_beat is not None and a.beat_count != self._last_beat)
        self._last_beat = a.beat_count
        self._flash *= math.exp(-dt / 0.11)
        if beat and self._clock - self._last_flash >= MIN_FLASH_GAP:
            self._flash, self._last_flash = 1.0, self._clock

    def _fx_strobe(self, key, cur, amt, audio):
        return self._simple(key, cur, amt, audio, u_flash=self._flash)

    _fx_invert = _fx_strobe

    def _fx_glitch(self, key, cur, amt, audio):
        hit = max(audio.snare, 0.6 * audio.drop)
        # New corruption pattern on each snare, otherwise about every sixth of a beat.
        gap = 10.0 / max(60.0, audio.bpm)
        if self._clock - self._seed_at > (0.05 if hit > 0.9 else gap):
            self._seed, self._seed_at = (self._seed * 1.6180339 + 3.7) % 97.0, self._clock
        return self._feedback(key, cur, amt, audio, u_seed=self._seed, u_hit=min(1.0, hit))

    def _fx_kaleido(self, key, cur, amt, audio):
        w = self._wedge
        goal = _WEDGES[min(len(_WEDGES) - 1, int(self.values[key] * len(_WEDGES)))]
        if w[2] == 0.0 and goal != w[0] and self.values[key] > 0:
            w[1] = goal
            if key not in self._active:
                w[0] = goal
        if w[1] != w[0]:
            w[2] = min(1.0, w[2] + min(0.1, audio.dt) / 0.35)
            if w[2] >= 1.0:
                w[0], w[2] = w[1], 0.0
        m = w[2] * w[2] * (3 - 2 * w[2])
        return self._simple(key, cur, amt, audio, u_na=float(w[0]), u_nb=float(w[1]), u_nmix=m)

    def _fx_streaks(self, key, cur, amt, audio):
        w, h = self.size
        small = (max(1, w // 4), max(1, h // 2))   # sharp vertically: thin lines
        s = [self._target(f"streak{i}", small) for i in range(4)]
        c = cur
        for i, stride in enumerate((2.0, 1.6, 6.0, 22.0)):  # first stride is in full-resolution pixels
            self._draw("streaks_blur", s[i], amt, dict(u_stride=stride * (1 if i == 0 else h / 270), u_first=float(i == 0)), u_src=c)
            c = s[i]
        return self._draw(key, self._next(cur), amt, u_src=cur, u_long=s[3], u_short=s[1])

    # -- beat repeat ---------------------------------------------------------------
    def _store(self, i):
        name = f"store{i}"
        if name not in self._t:
            k = min(1.0, 1080 / self.size[1])       # never keep more than 1080p
            self._t[name] = _Packed(self.gfx, (int(self.size[0] * k), int(self.size[1] * k)))
        return self._t[name]

    def _fx_stutter(self, key, cur, amt, audio):
        """Every beat plays its first 1/n live while recording it, then repeats
        that slice until the next beat. At full amount it holds one frame."""
        lp, knob = self._loop, self.values[key]
        if key not in self._active:
            lp.update(n=0, frames=[], frozen=False)
        beat_len = 60.0 / max(40.0, audio.bpm)
        freeze = knob > _LOOPS[-1][0]
        if freeze:
            if not lp["frozen"]:
                self._record(cur, lp, 0.0)
                lp["frames"] = lp["frames"][-1:]
                lp["frozen"] = True
            t, frames, rep = 0.0, lp["frames"], 1
        else:
            if lp["frozen"] or audio.beat or not lp["n"] or self._clock - lp["start"] > beat_len * 1.5:
                n = next(n for x, n in _LOOPS if knob <= x) if knob > 0 else lp["n"] or 2
                lp.update(n=n, start=self._clock, frames=[], frozen=False)
            t = self._clock - lp["start"]
            span = beat_len / lp["n"]
            if t < span:
                self._record(cur, lp, t, span / (_FRAMES - 1))
                return cur
            rep, t = divmod(t, span)
            frames = lp["frames"]
        pick = frames[0]
        for f in frames:
            if f[0] <= t:
                pick = f
        u = dict(u_zoom=min(0.10, 0.018 * rep) * knob, u_mix=min(1.0, amt / 0.12))
        return self._draw(key, self._next(cur), amt, u, u_src=cur, u_hold=pick[1])

    def _record(self, cur, lp, t, gap=0.0):
        f = lp["frames"]
        if len(f) < _FRAMES and (not f or t - f[-1][0] >= gap):
            f.append((t, self._draw("store", self._store(len(f)), 0.0, u_src=cur)))
        elif not gap:                               # freeze: always take this very frame
            f[-1] = (t, self._draw("store", f[-1][1], 0.0, u_src=cur))


class _Packed:
    """R11G11B10F target: half the memory of RGBA16F for the frame store."""
    _FORMAT = 0x8C3A

    def __init__(self, gfx, size):
        self.size = size
        self.tex = gfx.ctx.texture(size, 3, dtype="f2", internal_format=self._FORMAT)
        self.tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.tex.repeat_x = self.tex.repeat_y = False
        self.fbo = gfx.ctx.framebuffer([self.tex])

    def release(self):
        self.fbo.release()
        self.tex.release()
