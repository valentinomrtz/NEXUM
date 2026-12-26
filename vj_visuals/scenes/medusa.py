"""Medusa: a bioluminescent jellyfish swimming to the beat, with its bloom at depth."""
import math

import moderngl
import numpy as np

from ..core import geometry
from ..core.mathx import Spring, damp, lerp, rotate, translate
from ..core.scene import Param, Scene

ARMS, SEGS = 5, 88
# resting position, scale, seed, lean x, lean z; hero last (drawn front-most)
BLOOM = [
    (-7.0, 3.6, -13.0, 0.80, 5.3, 0.25, 0.1),
    (8.6, 2.2, -12.0, 0.95, 2.1, -0.35, 0.1),
    (2.9, 3.3, -11.0, 0.62, 7.7, 0.2, -0.1),
    (5.4, -0.9, -7.0, 0.60, 9.2, -0.3, 0.0),
    (-4.7, -0.9, -4.6, 0.66, 3.9, 0.4, 0.1),
    (-2.75, 1.75, -1.8, 0.30, 0.7, 0.35, 0.1),
    (0.40, 0.62, 0.0, 1.18, 1.4, -0.34, 0.16),
]


def organs():
    """Four ruffled horseshoe gonads, like a moon jelly's."""
    parts = []
    for i in range(4):
        def loop(t):
            a = 4.9 * (t - .5)
            r = 0.21 * (1 + 0.10 * np.sin(26 * t))
            return np.stack([r * np.sin(a), 0.03 * np.sin(31 * t), -r * np.cos(a)], -1)
        m = geometry.tube(loop, lambda t: 0.012 + 0.030 * np.sin(np.pi * np.clip(t, 0, 1)) ** 0.5
                          * (1 + 0.25 * np.sin(52 * t)), 160, 14, closed=False)
        parts.append(m.transformed(rotate((0, 1, 0), i * math.pi / 2) @ translate(0, 0.40, 0.31) @ rotate((1, 0, 0), 0.55)))
    return geometry.merge(parts)


class Medusa(Scene):
    name = "medusa"
    label = "Medusa"
    category = "Models"
    energy = (0.0, 0.75)
    params = (
        Param("pulse", "Swim pulse", 0.6),
        Param("length", "Tentacles", 0.5),
        Param("glow", "Bioluminescence", 0.5),
        Param("rays", "Sun rays", 0.5),
        Param("swarm", "Bloom", 0.7),
    )
    palettes = ("Aurora", "Ultraviolet", "Abyss", "Neon Tokyo")
    env = "void"
    look = dict(bloom=0.16, exposure=1.05)

    def setup(self):
        g = self.gfx
        self.sea = g.fullscreen("scenes/medusa_sea.frag")
        self.bell = g.program("scenes/medusa_bell.vert", "scenes/medusa_bell.frag")
        self.organ = g.program("scenes/medusa_organ.vert", "scenes/medusa_organ.frag")
        self.arm = g.program("scenes/medusa_arm.vert", "scenes/medusa_arm.frag")
        self.strand = g.program("scenes/medusa_tentacle.vert", "scenes/medusa_tentacle.frag")
        self.plankton = g.program("scenes/medusa_plankton.vert", "scenes/medusa_plankton.frag")
        self.shells = g.mesh(geometry.plane(1.0, 192, 64)), g.mesh(geometry.plane(1.0, 96, 24))     # hero, others
        self.organs = g.mesh(organs())
        self.ribbons = g.mesh(geometry.plane(1.0, 220, 8)), g.mesh(geometry.plane(1.0, 110, 4))
        self.phase, self.burst, self.last_drop = 0.0, 99.0, 0.0
        self.live, self.hit = 1.0, 0.0
        self.squeeze, self.surge = Spring(0, 160, 16), Spring(0, 26, 6)

    def update(self, a, flow):
        dt = min(a.dt, 0.05)
        # one stroke every two beats, phase-locked with a gentle correction so tempo changes never pop
        want = (a.beat_count + a.beat_phase) / 2
        err = (want - self.phase + 0.5) % 1.0 - 0.5
        self.phase += dt * a.bpm / 120 + err * (1 - math.exp(-6 * dt))
        if a.drop > self.last_drop + 0.3:
            self.burst = 0.0
        self.last_drop = a.drop
        self.hit = damp(self.hit, a.kick, 28 if a.kick > self.hit else 12, dt)
        self.burst = min(99.0, self.burst + dt)
        self.live = damp(self.live, 0.5 + 0.95 * a.energy, 1.5, dt)
        self.kick = self.squeeze.step(a.kick, a.dt)
        s = self.surge.step(1.2 * a.drop, a.dt)
        self.cam.fov = 40 + 2.5 * a.buildup
        self.cam.near, self.cam.far = 0.2, 60
        self.cam.orbit(0.22 * math.sin(flow * 0.09), -0.10 + 0.07 * math.sin(flow * 0.07),
                       5.9 - 0.6 * a.buildup - 0.3 * s, (0.05, 0.20, 0))
        self.cam.up = (0.06 * math.sin(flow * 0.08), 1, 0)

    def render(self, target):
        g, ctx = self.gfx, self.ctx
        hx, hy, hz, hs = BLOOM[-1][:4]
        u = dict(u_hit=self.hit, u_glow=(0.25 + 1.5 * self.p.glow) * self.live, u_rays=1.3 * self.p.rays, u_burst=self.burst,
                 u_hero=(hx, hy, hz, hs), u_pulse=1.5 * self.p.pulse, u_len=lerp(0.45, 1.5, self.p.length),
                 u_swarm=self.p.swarm)
        self.sea.run(target, **u)
        for sh in (self.bell, self.organ, self.arm, self.strand, self.plankton):
            sh.set(**u)
        n = len(BLOOM)
        for i, (x, y, z, scale, seed, lx, lz) in enumerate(BLOOM):
            hero = i == n - 1
            k = 1.0 if hero else min(1.0, max(0.0, self.p.swarm * (n - 1) * 1.15 - (n - 2 - i)))
            if k > 0.01:
                self._jelly((x, y, z, scale * k), (seed, lx, lz, self.kick), self.phase + (0 if hero else seed * 0.37), hero)
        g.state(depth=False, blend="add")
        g.points(self.plankton, 2600)

    def _jelly(self, place, char, phase, hero):
        g, ctx = self.gfx, self.ctx
        shell, ribbon = self.shells[not hero], self.ribbons[not hero]
        count, segs = (56, SEGS) if hero else (26, SEGS // 2)
        for sh in (self.bell, self.organ, self.arm, self.strand):
            sh.set(u_place=place, u_char=char, u_phase=phase % 1.0)
        g.state(depth=False, blend="premul", cull=True)
        ctx.cull_face = "front"
        self.bell.set(u_shell=1.0)
        shell.draw(self.bell)
        g.state(depth=False, blend="premul")
        self.strand.set(u_count=float(count), u_segs=float(segs - 1))
        g.instanced(self.strand, 2 * segs, count, mode=moderngl.TRIANGLE_STRIP)
        ribbon.draw(self.arm, instances=ARMS)
        self.organs.draw(self.organ)
        self.bell.set(u_shell=0.86)
        shell.draw(self.bell)
        g.state(depth=False, blend="premul", cull=True)
        ctx.cull_face = "back"
        self.bell.set(u_shell=1.0)
        shell.draw(self.bell)
        g.state(depth=False)
