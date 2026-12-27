"""Cymatics: luminous sand on a vibrating steel plate, drawing the figures of the music."""
import math

import moderngl
import numpy as np

from ..core import geometry
from ..core.mathx import Spring, damp, smoothstep
from ..core.scene import Param, Scene

SIDE = 560                                   # SIDE^2 grains
MODES = 5                                    # vibration modes per figure
BANDS = ((.02, .15), (.15, .3), (.3, .48), (.48, .68), (.68, .95))
SYMMETRY = (6, 8, 0, 5, 12, 7, 0, 10, 4, 9)  # n-fold figures; 0 = square Chladni plate


def bessel_table(orders=26, n=1024, x_max=60.0):
    """J_n(x) and J_n'(x), from Bessel's integral."""
    x = np.linspace(0, x_max, n)
    t = (np.arange(192) + .5) / 192 * np.pi
    s = np.outer(x, np.sin(t))
    c, s = np.cos(s), np.sin(s)
    j = np.stack([c @ np.cos(m * t) + s @ np.sin(m * t) for m in range(orders + 1)]) / 192
    d = np.empty_like(j)
    d[1:-1] = (j[:-2] - j[2:]) / 2
    d[0] = -j[1]
    return np.stack([j, d], -1)[:orders].astype("f4")


class Cymatics(Scene):
    name = "cymatics"
    label = "Cymatics"
    category = "Particles"
    energy = (0.15, 1.0)
    params = (
        Param("detail", "Complexity", 0.45),
        Param("bounce", "Bounce", 0.5),
        Param("grain", "Grain size", 0.45),
        Param("sparkle", "Sparkle", 0.5),
        Param("tilt", "Camera tilt", 0.5),
        Param("figure", "Figure", 0.0),
    )
    palettes = ("Neon Tokyo", "Gold Noir", "Aurora")
    env = "studio"
    env_intensity = 0.8
    look = dict(bloom=0.13, exposure=1.05)
    dof = dict(aperture=0.35)

    def setup(self):
        g = self.gfx
        self.field_pass = g.fullscreen("scenes/cymatics_field.frag")
        self.sim = g.fullscreen("scenes/cymatics_sim.frag")
        self.backdrop = g.fullscreen("scenes/cymatics_back.frag")
        self.plate = g.program("scenes/cymatics_plate.vert", "scenes/cymatics_plate.frag")
        self.grains = g.program("scenes/cymatics_grain.vert", "scenes/cymatics_grain.frag")
        self.mirror = g.program("scenes/cymatics_grain.vert", "scenes/cymatics_grain.frag", defines={"MIRROR": 1})
        self.splat = g.program("scenes/cymatics_splat.vert", "scenes/cymatics_splat.frag")
        self.bessel = g.data_texture(bessel_table(), linear=True)
        self.field = g.target((512, 512), dtype="f4")
        self.light = g.target((512, 512))
        self.state = g.pingpong((SIDE, SIDE), dtype="f4", count=2)
        for t in self.state.src.texs + self.state.dst.texs:
            t.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self.disc = g.mesh(geometry.parametric(self._disc, 200, 288))
        self.reset = True
        self.bands = np.zeros(5)
        self.slow = np.full(5, .3)
        self.latched = np.zeros(5)
        self.counter, self.figure_knob = 0, 0
        self.a = self.b = self._figure(np.array([.6, .5, .4, .3, .3]))
        self.blend, self.held = 1.0, 0.0
        self.prev_kick = self.prev_drop = 0.0
        self.last_bar = -1
        self.impulse = self.blast = 0.0
        self.punch, self.spin, self.vib = Spring(0, 70, 9), 0.0, 0.0
        self.agitation = 0.4

    @staticmethod
    def _disc(u, v):
        """Flat plate, a rounded machined lip, and a flat outer ring that carries the spectrum lights."""
        r = np.interp(u, [0, .86, .9, 1], [0, 1, 1.035, 1.17])
        y = np.where(u < .86, 0, np.where(u < .9, .022 * np.sin(np.pi * (u - .86) / .04), -.012 - .5 * np.maximum(u - .985, 0)))
        a = v * 2 * np.pi
        return np.stack([r * np.sin(a), y, r * np.cos(a)], -1)

    # -- figures ---------------------------------------------------------------
    def _figure(self, bands):
        """Turn a spectrum fingerprint into plate modes: rows of (kind, n, k, weight)."""
        n = SYMMETRY[(self.counter + self.figure_knob) % len(SYMMETRY)]
        w = (bands / (bands.max() + 1e-3)) ** 1.5
        centroid = float((w * np.arange(5)).sum() / (w.sum() + 1e-3)) / 4
        rng = np.random.default_rng(self.counter + 31 * self.figure_knob)
        rows = []
        for i in range(MODES):
            if n:
                order = (n, 0, 2 * n, n, 0)[i]
                k = 14 + 6.5 * i + 9 * centroid + rng.uniform(-1.5, 1.5) + .4 * order
                rows.append((0, order, k, (.35 + w[i]) * (1, .8, .75, .5, .35)[i]))
            else:
                p, q = sorted(rng.choice(np.arange(1, 7 + i), 2, replace=False))
                rows.append((1, p, q + (1 if centroid > .5 else 0), (.25 + w[i]) * (.5, .45, .35, .2, .12)[i]))
        return np.array(rows, "f4")

    def _change(self):
        self.counter += 1
        s = smoothstep(0, 1, self.blend)
        if s < .5:                       # interrupted early: keep the figure that is still dominant
            self.b = self.a
        self.a, self.b = self.b, self._figure(self.slow)
        self.latched = self.slow.copy()
        self.blend, self.held = 0.0, 0.0

    def _listen(self, a):
        n = len(a.spectrum)
        raw = np.array([a.spectrum[int(lo * n):int(hi * n)].mean() for lo, hi in BANDS])
        self.bands += (raw - self.bands) * (1 - math.exp(-8 * a.dt))
        self.slow += (raw - self.slow) * (1 - math.exp(-1.5 * a.dt))
        self.held += a.dt
        knob = int(self.values["figure"] * (len(SYMMETRY) - .01))
        dropped = a.drop > self.prev_drop + .3
        bar = a.beat_count // 4
        if self.reset or knob != self.figure_knob:
            self.figure_knob = knob
            self._change()
        elif dropped:
            self._change()
        elif bar != self.last_bar:
            na, nb = self.slow / (self.slow.sum() + .05), self.latched / (self.latched.sum() + .05)
            moved = np.abs(na - nb).sum()
            if self.held > 14 or (self.held > 3.5 and moved > .22):
                self._change()
        self.last_bar = bar
        hit = a.kick > self.prev_kick + .25
        self.impulse = a.kick * (.35 + 1.1 * self.p.bounce) if hit else 0.0
        self.blast = 1.0 if dropped else 0.0
        self.prev_kick, self.prev_drop = a.kick, a.drop

    def update(self, a, flow):
        self._listen(a)
        self.blend = min(1.0, self.blend + a.dt / 1.1)
        self.agitation = damp(self.agitation, .35 + .5 * a.level + .5 * a.buildup, 3, a.dt)
        self.spin += a.dt * (.02 + .03 * a.energy)
        self.vib += a.dt * (5 + 5 * a.energy + 9 * a.buildup)
        k = self.punch.step(a.kick * .5 + a.drop * .8, a.dt)
        pitch = .42 + .75 * self.p.tilt + .1 * math.sin(flow * .11) - .16 * a.drop
        dist = 1.95 - .1 * k + .75 * a.drop - .12 * a.buildup + .1 * math.sin(flow * .07)
        self.cam.fov = 40 - 2.0 * k
        self.cam.orbit(.25 * math.sin(flow * .06) + flow * .02, pitch, dist, (0, -.03 + .22 * a.drop, 0))
        self.focus = dist - .05

    def render(self, target):
        g, p = self.gfx, self.p
        live = 1 + .5 * np.clip(self.bands - self.slow, -.5, .5)
        ma, mb = self.a.copy(), self.b.copy()
        ma[:, 3] *= live
        mb[:, 3] *= live
        self.field_pass.tex(u_bessel=self.bessel).run(
            self.field, u_a=ma, u_b=mb, u_blend=smoothstep(0, 1, self.blend), u_scale=.62 + .75 * p.detail, u_spin=self.spin)

        amp = (.02 + .035 * self.agitation) * math.cos(self.vib)
        self.sim.tex(u_pos=self.state.src.texs[0], u_vel=self.state.src.texs[1], u_field=self.field)
        self.sim.run(self.state.dst, u_reset=self.reset, u_impulse=self.impulse, u_blast=self.blast,
                     u_agitation=self.agitation, u_amp=amp)
        self.state.swap()
        self.reset = False
        pos, vel = self.state.src.texs

        n = SIDE * SIDE
        common = dict(u_side=SIDE, u_amp=amp, u_grain=.55 + 1.0 * p.grain, u_sparkle=p.sparkle)
        self.light.use()
        self.light.clear(0, 0, 0, 0)
        g.state(depth=False, blend="add")
        self.splat.set(**common).tex(u_pos=pos, u_vel=vel, u_field=self.field)
        g.points(self.splat, n)
        self.light.tex.build_mipmaps()
        self.light.tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)

        self.backdrop.run(target)
        g.state(depth=True)
        self.plate.set(**common).tex(u_field=self.field, u_light=self.light)
        self.disc.draw(self.plate)
        g.state(depth=False, blend="add")
        self.mirror.set(**common).tex(u_pos=pos, u_vel=vel, u_field=self.field)
        g.points(self.mirror, n // 3)
        g.state(depth=True)
        self.grains.set(**common).tex(u_pos=pos, u_vel=vel, u_field=self.field)
        g.points(self.grains, n)
