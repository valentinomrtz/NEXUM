"""Metamorphosis: faces melting slowly into one another, through liquid, psychedelic colour.

The faces are the user's own photos, cut and eye-aligned by tools/make_faces.py into
<settings folder>/caras. They are personal, so they never ship with the program; with
no faces there, abstract stand-ins keep the visual working.
"""
import math
import random

import moderngl
import numpy as np

from ..core.mathx import Spring, damp, smoothstep
from ..core.scene import Param, Scene

MAX_FACES = 48
SIZE = 512


def faces_dir():
    from ..project import config_dir
    return config_dir() / "caras"


def _load(folder):
    """RGB uint8 arrays of the faces in `folder`, SIZE x SIZE."""
    try:
        from PIL import Image
    except ImportError:
        return []
    out = []
    try:
        files = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png")
                       and not p.name.startswith("_"))
    except OSError:
        return []
    for p in files[:MAX_FACES]:
        try:
            im = Image.open(p).convert("RGB")
            if im.size != (SIZE, SIZE):
                im = im.resize((SIZE, SIZE), Image.LANCZOS)
            out.append(np.asarray(im))
        except Exception:
            continue
    return out


def _stand_ins():
    """Two abstract 'faces' (soft rings and blobs) so the visual works without photos."""
    y, x = np.mgrid[0:SIZE, 0:SIZE] / SIZE - 0.5
    r = np.hypot(x, y)
    out = []
    for k in (7.0, 11.0):
        v = 0.5 + 0.5 * np.cos(r * k * math.tau - np.arctan2(y, x) * 3)
        v *= np.clip(1.2 - r * 2.2, 0, 1)
        out.append((np.stack([v, v ** 1.5, v ** 0.7], -1) * 255).astype(np.uint8))
    return out


class Faces(Scene):
    name = "faces"
    label = "Metamorphosis"
    category = "Abstract"
    energy = (0.0, 0.85)
    params = (
        Param("pace", "Morph pace", 0.3),
        Param("melt", "Melt", 0.55),
        Param("trip", "Psychedelia", 0.6),
        Param("trails", "Trails", 0.5),
        Param("mirror", "Mirror", 0.25),
    )
    palettes = ("Ultraviolet", "Neon Tokyo", "Aurora", "Sunset", "Acid")
    env = "void"
    msaa = False
    render_scale = 0.8
    look = dict(bloom=0.14, exposure=1.0)

    def setup(self):
        g = self.gfx
        pics = _load(faces_dir())
        self.real = len(pics) >= 2
        pics = pics if self.real else _stand_ins()
        self.faces = []
        for a in pics:
            t = self.ctx.texture((SIZE, SIZE), 3, np.ascontiguousarray(a).tobytes(), alignment=1)
            t.build_mipmaps()
            t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
            t.repeat_x = t.repeat_y = False
            self.faces.append(t)
        self.morph = g.fullscreen("scenes/faces.frag")
        self.copy = g.fullscreen("post/copy.frag")
        self.fb = g.pingpong(self.size, dtype="f2")
        self.fb.clear()
        self.order = []
        self.a, self.b = self._next(), self._next()
        self.t, self.hold = 0.0, 0.0              # morph progress 0..1, pause on each face
        self.punch, self.flash = Spring(0, 60, 8), 0.0
        self.swell, self.hue = 0.0, random.random()

    def resize(self, size):
        self.fb.release()
        self.size = tuple(size)
        self.fb = self.gfx.pingpong(self.size, dtype="f2")
        self.fb.clear()

    def triggered(self):
        self.t, self.hold = 0.0, 1.5

    def _next(self):
        """Shuffled order, no face twice in a row."""
        if not self.order:
            self.order = list(range(len(self.faces)))
            random.shuffle(self.order)
            if len(self.order) > 1 and getattr(self, "b", None) == self.order[0]:
                self.order.append(self.order.pop(0))
        return self.order.pop(0)

    def update(self, a, flow):
        p = self.p
        # Slow: 24 s per morph at pace 0, 7 s at pace 1; a little faster when the track is intense.
        seconds = 24.0 - 17.0 * p.pace
        speed = (1.0 + 0.35 * a.energy + 0.6 * a.buildup) / seconds
        if self.hold > 0:
            self.hold -= a.dt
        else:
            self.t += a.dt * speed
        if a.drop > 0.93 and self.t < 0.5:          # the drop jumps ahead to the melt
            self.t = max(self.t, 0.5)
            self.flash = 1.0
        if self.t >= 1.0:
            self.a, self.b = self.b, self._next()
            self.t, self.hold = 0.0, 2.0 + 4.0 * (1.0 - p.pace)
        self.flash = max(0.0, self.flash - a.dt * 1.5)
        k = self.punch.step(a.kick, a.dt)
        self.swell = damp(self.swell, a.bass, 2.5, a.dt)
        self.hue += a.dt * (0.02 + 0.06 * p.trip * (0.4 + a.energy)) + 0.01 * a.snare
        m = smoothstep(0.0, 1.0, self.t)
        m = m * m * (3 - 2 * m)                     # extra ease: long rests on each face
        self.u = dict(
            u_m=m, u_melt=p.melt * (0.35 + 0.65 * math.sin(math.pi * m)) + 0.25 * self.swell * p.melt,
            u_trip=p.trip, u_hue=self.hue, u_kick=k, u_flash=self.flash, u_mirror=p.mirror,
            u_zoom=1.0 + 0.04 * k + 0.05 * math.sin(flow * 0.05), u_spin=0.08 * math.sin(flow * 0.031),
            u_real=float(self.real), u_hat=a.hat, u_trails=p.trails)

    def render(self, target):
        self.morph.tex(u_a=self.faces[self.a], u_b=self.faces[self.b], u_prev=self.fb.src).run(self.fb.dst, **self.u)
        self.fb.swap()
        target.use()
        self.copy.tex(u_src=self.fb.src).run(target)
