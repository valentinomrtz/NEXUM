"""Fractal Temple: a flight down the nave of an endless Apollonian cathedral."""
import math

import numpy as np

from ..core.mathx import Spring, damp, translate
from ..core.scene import Param, Scene

BAY = 2.0        # the lattice repeats every 2 units: wrapping the camera keeps float precision for hours

HALTON = ((.5, .333), (.25, .667), (.75, .111), (.125, .444), (.625, .778), (.375, .222), (.875, .556), (.0625, .889))


class Temple(Scene):
    name = "temple"
    label = "Fractal Temple"
    category = "Worlds"
    energy = (0.1, 1.0)
    params = (
        Param("morph", "Morph", 0.5),
        Param("veins", "Glowing veins", 0.6),
        Param("shafts", "Light shafts", 0.6),
        Param("fog", "Fog", 0.5),
        Param("rose", "Rose window", 0.6),
        Param("speed", "Flight speed", 0.45),
    )
    palettes = ("Ember", "Sunset", "Neon Tokyo", "Aurora", "Ultraviolet")
    env = "horizon"
    msaa = False
    render_scale = 0.8
    look = dict(bloom=0.14, exposure=1.0, aberration=0.015)

    def setup(self):
        self.main = self.gfx.fullscreen("scenes/temple.frag")
        self.resolve = self.gfx.fullscreen("scenes/temple_resolve.frag")
        self.copy = self.gfx.fullscreen("post/copy.frag")
        self.resize(self.size)
        self.travel, self.age, self.fold = 0.0, 9.0, 0.0
        self.last_flow = None
        self.punch, self.swell = Spring(0, 90, 11), Spring(0, 26, 7)

    def resize(self, size):
        self.raw, self.hist = self.gfx.target(size), self.gfx.pingpong(size)
        self.prev_vp, self.prev_base, self.frame = None, 0.0, 0

    def triggered(self):
        self.prev_vp = None

    def update(self, a, flow):
        p = self.p
        step = 0.0 if self.last_flow is None else min(0.2, max(0.0, flow - self.last_flow))
        self.last_flow = flow
        self.travel += step * (0.15 + 1.3 * p.speed) * (1 + 0.8 * a.buildup)
        if a.drop > 0.93 and self.age > 2:
            self.age = 0.0
        self.age += a.dt
        k = self.punch.step(a.kick, a.dt)
        self.fold = damp(self.fold, a.bass, 5, a.dt)
        swell = self.swell.step(0.6 * a.drop - 0.35 * a.buildup, a.dt)
        z = -(self.travel % BAY)
        x = 0.25 * math.sin(self.travel * 0.43)
        y = 0.02 + 0.10 * math.sin(self.travel * 0.31 + 1)
        self.cam.pos = np.array([x, y, z])
        self.cam.target = np.array([0.8 * math.sin(self.travel * 0.23 + 0.4), 0.20 + 0.16 * math.sin(self.travel * 0.37), z - 3.0])
        self.cam.up = (0.20 * math.sin(self.travel * 0.29 + 0.5), 1, 0)
        self.cam.fov = 66 + 4 * k + 9 * a.buildup + 14 * math.exp(-self.age * 1.6)
        self.cam.near, self.cam.far = 0.02, 30
        self.u = dict(
            u_base=self.travel - self.travel % BAY,
            u_size=1.17 + 0.16 * (p.morph - 0.5) + 0.05 * math.sin(flow * 0.21) + 0.035 * self.fold + 0.07 * swell,
            u_veins=p.veins, u_shafts=p.shafts, u_fog=p.fog, u_rose=p.rose, u_age=self.age,
            u_punch=k)

    def render(self, target):
        vp, base = self.cam.proj(self.size[0] / self.size[1]) @ self.cam.view(), self.u["u_base"]
        keep = 0.0 if self.prev_vp is None else 0.86
        prev = vp if self.prev_vp is None else self.prev_vp @ translate(0, 0, self.prev_base - base)
        self.frame += 1
        i = self.frame % 8
        self.main.run(self.raw, u_jitter=(HALTON[i][0] - 0.5, HALTON[i][1] - 0.5), **self.u)
        self.resolve.tex(u_now=self.raw, u_hist=self.hist.src).run(self.hist.dst, u_prev_vp=prev, u_keep=keep)
        self.hist.swap()
        self.copy.tex(u_src=self.hist.src).run(target)
        self.prev_vp, self.prev_base = vp, base
