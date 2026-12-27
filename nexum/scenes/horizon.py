"""Horizon: a landscape made of the last seconds of music, under a huge sun."""
import math

import numpy as np

from ..core import geometry
from ..core.mathx import Spring
from ..core.scene import Param, Scene


class Horizon(Scene):
    name = "horizon"
    label = "Horizon"
    category = "Worlds"
    energy = (0.15, 0.8)
    params = (
        Param("height", "Height", 0.55),
        Param("wire", "Lines", 0.6),
        Param("sun", "Sun", 0.7),
        Param("fog", "Haze", 0.5),
    )
    palettes = ("Sunset", "Neon Tokyo", "Ultraviolet")
    env = "horizon"
    look = dict(bloom=0.16, exposure=1.05)

    def setup(self):
        self.sky = self.gfx.fullscreen("scenes/horizon_sky.frag")
        self.ground = self.gfx.program("scenes/horizon.vert", "scenes/horizon.frag")
        self.mesh = self.gfx.mesh(geometry.plane(1.0, 300, 300))
        self.bump = Spring(0, 90, 11)

    def update(self, a, flow):
        k = self.bump.step(a.kick, a.dt)
        self.cam.fov = 58 - 3 * k - 9 * a.buildup + 16 * a.drop ** 2
        self.cam.pos = np.array([math.sin(flow * 0.13) * 1.6, 1.15 + 0.25 * math.sin(flow * 0.2) + 0.06 * k, 7.0])
        self.cam.target = np.array([math.sin(flow * 0.09) * 0.8, 1.35, -6.0])
        self.cam.up = (math.sin(flow * 0.11) * 0.06, 1, 0)

    def render(self, target):
        u = dict(u_height=self.p.height, u_wire=self.p.wire, u_sun=self.p.sun, u_fog=self.p.fog)
        self.sky.run(target, **u)
        self.gfx.state(depth=True)
        self.ground.set(**u)
        self.mesh.draw(self.ground)
