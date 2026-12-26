"""Singularity: a black hole bending the light of its own accretion disk."""
import math

import moderngl
import numpy as np

from ..core.mathx import Spring, damp, smoothstep
from ..core.scene import Param, Scene


class Singularity(Scene):
    name = "singularity"
    label = "Singularity"
    category = "Worlds"
    energy = (0.1, 1.0)
    params = (
        Param("gravity", "Gravity", 0.6),
        Param("spin", "Disk spin", 0.5),
        Param("size", "Disk size", 0.55),
        Param("jet", "Jet", 0.6),
        Param("nebula", "Nebula", 0.6),
        Param("tilt", "Tilt", 0.4),
    )
    palettes = ("Ember", "Neon Tokyo", "Sunset", "Ultraviolet", "Aurora")
    env = "void"
    msaa = False
    render_scale = 0.9
    look = dict(bloom=0.15, exposure=1.0, aberration=0.02)

    def setup(self):
        # Polar plasma texture (angle x radius), baked once; mips keep the lensed images free of shimmer.
        self.plasma = self.gfx.target((1024, 512), wrap=True)
        self.gfx.fullscreen("scenes/singularity_plasma.frag").run(self.plasma)
        self.plasma.tex.build_mipmaps()
        self.plasma.tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        self.main = self.gfx.fullscreen("scenes/singularity.frag")
        self.punch, self.jet, self.jet_len = Spring(0, 70, 9), Spring(0, 40, 11), 0.0
        self.phase, self.dive, self.age = 0.0, 0.0, 9.0

    def update(self, a, flow):
        p = self.p
        self.phase += a.dt * (0.25 + 1.5 * p.spin) * (0.45 + 0.6 * a.energy + 1.6 * a.buildup + 0.5 * a.kick)
        if a.drop > 0.93 and self.age > 2:
            self.age = 0.0
        self.age += a.dt
        k = self.punch.step(a.kick + 2.0 * a.drop, a.dt)
        self.dive = damp(self.dive, a.buildup, 1.6, a.dt)
        jet = self.jet.step(p.jet * (1.5 * min(1, a.drop * 1.4) + 0.55 * smoothstep(0.6, 0.95, a.energy)), a.dt)
        swoop = smoothstep(0.2, 1.0, 0.5 + 0.5 * math.sin(flow * 0.11 + 0.6))
        dist = 17.5 - 4.2 * swoop - 3.6 * self.dive + 0.55 * k
        pitch = 0.05 + 0.42 * p.tilt * (1.0 + 0.55 * math.sin(flow * 0.083 + 1.0)) - 0.05 * self.dive
        self.cam.orbit(flow * 0.06, pitch, dist)
        roll = -0.30 + 0.16 * math.sin(flow * 0.05)
        self.cam.up = (math.sin(roll) * math.cos(flow * 0.06), math.cos(roll), -math.sin(roll) * math.sin(flow * 0.06))
        self.cam.fov = 46 + 7 * self.dive
        self.u = dict(u_rs=0.55 + 0.75 * p.gravity, u_outer=5.0 + 7 * p.size + 0.8 * a.energy, u_phase=self.phase,
                      u_jet=max(0.0, jet), u_nebula=p.nebula, u_age=self.age)

    def render(self, target):
        self.main.tex(u_plasma=self.plasma).run(target, **self.u)
