"""Strange Attractor: silk veils of light drawn by chaotic systems, like a long exposure."""
import math

import moderngl
import numpy as np

from ..core.mathx import Spring, damp, smoothstep
from ..core.scene import Param, Scene

BUNDLES, STRANDS = 44, 48        # each bundle is a sheet of neighbouring trajectories
STEPS, WINDOW = 512, 224         # samples per trajectory / visible at once

SYSTEMS = {
    "Aizawa": lambda x, y, z: ((z - .7) * x - 3.5 * y, 3.5 * x + (z - .7) * y,
                               .6 + .95 * z - z ** 3 / 3 - (x * x + y * y) * (1 + .25 * z) + .1 * z * x ** 3),
    "Halvorsen": lambda x, y, z: (-1.4 * x - 4 * y - 4 * z - y * y, -1.4 * y - 4 * z - 4 * x - z * z,
                                  -1.4 * z - 4 * x - 4 * y - x * x),
    "Lorenz": lambda x, y, z: (10 * (y - x), x * (28 - z) - y, x * y - 8 / 3 * z),
    "Thomas": lambda x, y, z: (np.sin(y) - .2 * x, np.sin(z) - .2 * y, np.sin(x) - .2 * z),
    "Dadras": lambda x, y, z: (y - 3 * x + 2.7 * y * z, 1.7 * y - x * z + z, 2 * x * y - 9 * z),
    "Chen": lambda x, y, z: (40 * (y - x), -12 * x - x * z + 28 * y, x * y - 3 * z),
}
START = {"Lorenz": (3, 3, 20), "Chen": (3, 3, 20), "Thomas": (1, .2, .4), "Dadras": (4, 2, 2)}


def trace(name, seed=1):
    """(lines, STEPS, 4): positions framed for a 16:9 view, and speed 0..1.
    Integrated at nearly constant speed so that every curve is evenly sampled."""
    f = SYSTEMS[name]
    rng = np.random.default_rng(seed)

    def rk4(p, ds, vm):
        def g(q):
            d = np.stack(f(*q))
            return d / (np.sqrt((d * d).sum(0)) + .3 * vm)
        a = g(p)
        b = g(p + a * ds / 2)
        c = g(p + b * ds / 2)
        return p + (a + 2 * b + 2 * c + g(p + c * ds)) * ds / 6

    # Settle on the attractor in real time, then learn its size and typical speed
    p = np.array(START.get(name, (.1, .1, .1)), float)[:, None] + rng.normal(size=(3, BUNDLES)) * (2 if name == "Thomas" else .3)
    dt = {"Thomas": .08, "Aizawa": .015, "Halvorsen": .006, "Dadras": .01}.get(name, .005)
    cloud = []
    for i in range(2200):
        q = p + dt / 2 * np.stack(f(*p))
        p = p + dt * np.stack(f(*q))
        if i > 800 and i % 10 == 0:
            cloud.append(p)
    cloud = np.concatenate(cloud, 1)
    vm = np.sqrt((np.stack(f(*cloud)) ** 2).sum(0)).mean()
    mid = np.percentile(cloud, [1, 99], axis=1).mean(0)[:, None]
    _, axes = np.linalg.eigh(np.cov(cloud - mid))
    axes = axes[:, ::-1].T                                   # widest axis to x, thinnest to z
    if np.linalg.det(axes) < 0:
        axes[2] *= -1
    ext = np.percentile(np.abs(axes @ (cloud - mid)), 99, axis=1)
    size = 1 / min(1.55 / ext[0], .98 / ext[1])

    d = np.stack(f(*p))
    side = np.cross(d, rng.normal(size=(3, BUNDLES)), axis=0)
    side /= np.linalg.norm(side, axis=0) + 1e-9
    t = np.linspace(-1, 1, STRANDS)
    p = (p[:, :, None] + .055 * size * side[:, :, None] * t).reshape(3, -1)
    out = np.empty((STEPS, 4, p.shape[1]), "f4")
    for i in range(STEPS):
        out[i, :3] = p
        p = rk4(p, .036 * size, vm)
    v = np.sqrt((np.stack(f(*out[:, :3].transpose(1, 0, 2))) ** 2).sum(0))
    out[:, :3] = np.einsum("ij,sjn->sin", axes, out[:, :3] - mid) / size
    out[:, 3] = v / (v + vm)
    return np.nan_to_num(np.clip(out.transpose(2, 0, 1), -4, 4))


class Attractor(Scene):
    name = "attractor"
    label = "Strange Attractor"
    category = "Abstract"
    energy = (0.0, 0.85)
    params = (
        Param("form", "Form", 0.0),
        Param("width", "Thread", 0.4),
        Param("pulse", "Light pulses", 0.55),
        Param("focus", "Depth of field", 0.5),
        Param("zoom", "Zoom", 0.5),
    )
    palettes = ("Aurora", "Sunset", "Ultraviolet")
    env = "void"
    msaa = False
    look = dict(bloom=0.16, exposure=1.0)

    def setup(self):
        g = self.gfx
        self.veil = g.program("scenes/attractor.vert", "scenes/attractor.frag")
        self.dust = g.program("scenes/attractor_dust.vert", "scenes/attractor_dust.frag")
        self.backdrop = g.fullscreen("scenes/attractor_back.frag")
        self.paths = []
        for name in SYSTEMS:
            t = self.ctx.texture((STEPS, BUNDLES * STRANDS), 4, trace(name).astype("f2").tobytes(), dtype="f2")
            t.filter = (moderngl.NEAREST, moderngl.NEAREST)
            self.paths.append(t)
        self.src = self.dst = self.knob = self.auto = 0
        self.blend, self.started, self.last_slot = 1.0, False, None
        self.travel = self.wave = 0.0
        self.wave_amp = self.prev_kick = self.prev_drop = 0.0
        self.swell, self.punch = Spring(0, 80, 10), Spring(0, 50, 8)
        self.bright = 0.6

    def _go(self, i):
        if i != self.dst:
            if self.blend > .5:
                self.src = self.dst
            self.dst, self.blend = i, 0.0

    def update(self, a, flow):
        n = len(self.paths)
        knob, slot = int(self.values["form"] * (n - .01)), a.beat_count // 32
        dropped = a.drop > self.prev_drop + .3
        if not self.started:
            self.started, self.knob, self.src, self.dst = True, knob, knob, knob
        elif knob != self.knob:
            self.knob, self.auto = knob, 0
            self._go(knob)
        elif slot != self.last_slot or dropped:
            self.auto += 1
            self._go((self.knob + self.auto) % n)
        self.last_slot = slot
        self.blend = min(1.0, self.blend + a.dt / (1.6 if a.drop > .3 else 4.0))
        if a.kick > self.prev_kick + .25:
            self.wave, self.wave_amp = 0.0, max(a.kick, 3.5 * a.drop)
        self.prev_kick, self.prev_drop = a.kick, a.drop
        self.wave += a.dt * 3.2
        self.travel = (self.travel + a.dt * (.045 + .075 * a.energy + .05 * a.bass)) % 1.0
        self.bright = damp(self.bright, .40 + .40 * a.energy + .25 * a.buildup + .5 * a.drop, 2 if a.drop < .3 else 12, a.dt)
        k, d = self.swell.step(.5 * a.bass + .5 * a.kick, a.dt), self.punch.step(a.drop, a.dt)
        self.scale = 1 + .05 * k + .25 * d - .10 * a.buildup
        dist = 3.35 - 1.5 * self.p.zoom + .15 * math.sin(flow * .11) - .25 * a.buildup
        self.cam.fov = 42 - 2 * k + 6 * d
        self.cam.orbit(.7 * math.sin(flow * .085), .30 * math.sin(flow * .06 + .6), dist)
        self.cam.up = (.18 * math.sin(flow * .05), 1, 0)
        self.focus = dist - .35

    def render(self, target):
        g, p = self.gfx, self.p
        self.backdrop.run(target)
        g.state(depth=False, blend="add")
        u = dict(u_scale=self.scale, u_focus=self.focus, u_dof=p.focus, u_wave=self.wave,
                 u_wave_amp=self.wave_amp * math.exp(-1.1 * self.wave), u_bright=self.bright)
        self.veil.set(u_strands=STRANDS, u_window=WINDOW, u_steps=STEPS, u_travel=self.travel,
                      u_blend=self.blend, u_width=.45 + 1.4 * p.width, u_pulse=p.pulse, **u)
        self.veil.tex(u_a=self.paths[self.src], u_b=self.paths[self.dst])
        g.instanced(self.veil, 2 * WINDOW, BUNDLES * STRANDS, moderngl.TRIANGLE_STRIP)
        self.dust.set(**u)
        g.points(self.dust, 260)
