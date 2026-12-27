"""Monoliths: a kinetic floor of 5000 blocks. Heights live in a small GPU texture and
chase the current arrangement with springs, so every change has weight and never pops."""
import math

import numpy as np

from ..core import geometry as geo
from ..core.mathx import Spring, normalize, smoothstep
from ..core.scene import Param, Scene

N, PITCH = 72, 0.38
PATTERNS = 6      # waves, rings, glyphs, spheres, spectrum, vortex (see monoliths_sim.frag)


class Monoliths(Scene):
    name = "monoliths"
    label = "Monoliths"
    category = "Abstract"
    energy = (0.1, 0.95)
    params = (
        Param("pattern", "Pattern (0 = auto)", 0.0),
        Param("height", "Height", 0.5),
        Param("impact", "Kick impact", 0.55),
        Param("glow", "Lit blocks", 0.55),
        Param("orb", "Light orb", 0.6),
        Param("tilt", "Tilting tops", 0.5),
    )
    palettes = ("Neon Tokyo", "Sunset", "Aurora", "Gold Noir")
    env = "studio"
    env_intensity = 0.55
    look = dict(bloom=0.12, exposure=1.05)

    def setup(self):
        g = self.gfx
        i = np.arange(N * N)
        self.cells = np.stack([i % N, i // N], -1).astype("f4")
        inst = dict(instances=self.cells, inst_format="2f", inst_attrs=("in_cell",))
        self.blocks = g.mesh(geo.rounded_box(1, 1, 1, 0.09, 1), **inst)
        self.casters = g.mesh(_box(), **inst)
        self.draw = g.program("scenes/monoliths.vert", "scenes/monoliths.frag")
        self.depth = g.program("scenes/monoliths.vert", "scenes/monoliths_depth.frag", defines={"DEPTH": 1})
        self.sim = g.fullscreen("scenes/monoliths_sim.frag")
        self.spread = g.fullscreen("scenes/monoliths_spread.frag")
        self.back = g.fullscreen("scenes/monoliths_back.frag")
        self.orb_prog = g.program("scenes/monoliths_orb.vert", "scenes/monoliths_orb.frag")
        self.ball = g.mesh(geo.icosphere(4))
        self.state = g.pingpong((N, N), dtype="f4", count=2)
        self.state.clear(0, 0, 0, 0)
        self.soft = g.target((N, N), dtype="f4")
        self.shadow = g.shadow_map(2048)
        self.a = self.b = 0
        self.mix = 1.0
        self.kick_wave, self.kick_power = 99.0, 0.0
        self.drop_wave, self.last_drop = 99.0, 0.0
        self.orb = np.array([0.0, 2.6, 0.0])
        self.punch, self.lift = Spring(0, 130, 13), Spring(2.4, 26, 7)
        self.dt = 1 / 60

    def update(self, a, flow):
        self.dt = a.dt
        k = self.punch.step(a.kick, a.dt)
        if self.p.pattern > 0.04:
            want = min(PATTERNS - 1, int(self.p.pattern * PATTERNS))
        else:
            want = (a.beat_count // 32) % PATTERNS
        if want != self.b and self.mix >= 1:
            self.a, self.b, self.mix = self.b, want, 0.0
        self.mix = min(1.0, self.mix + a.dt / 2.2)

        # Shock waves run outwards from below the orb
        if a.beat and a.kick > 0.5:
            self.kick_wave, self.kick_power = 0.0, a.kick
        if a.drop > self.last_drop + 0.3:
            self.drop_wave = 0.0
        self.last_drop = a.drop
        self.kick_wave = min(99.0, self.kick_wave + 11 * a.dt)
        self.drop_wave = min(99.0, self.drop_wave + 9 * a.dt)

        y = self.lift.step(2.5 + 0.4 * math.sin(flow * 0.5) + 2.6 * a.buildup - 1.1 * smoothstep(0.7, 1, a.drop), a.dt)
        self.orb = np.array([1.7 * math.sin(flow * 0.23) * (1 - a.buildup), y, 1.4 * math.sin(flow * 0.31 + 1) * (1 - a.buildup)])
        self.kick = k

        dist = 9.6 + 1.2 * math.sin(flow * 0.11) - 1.6 * a.buildup + 1.5 * smoothstep(0.2, 1, a.drop) - 0.35 * k
        self.cam.orbit(flow * 0.07 + 0.6, 0.52 + 0.14 * math.sin(flow * 0.09 + 2), dist, (0, 0.35 + 0.9 * a.buildup, 0))
        self.cam.up = (0.06 * math.sin(flow * 0.17), 1, 0)
        self.cam.fov, self.cam.far = 46 - 2 * k, 60.0

    def render(self, target):
        g = self.gfx
        s = self.sim.shader
        self.sim.tex(u_state=self.state.src.texs[0], u_look=self.state.src.texs[1])
        s.set(u_a=self.a, u_b=self.b, u_mix=self.mix, u_height=self.p.height, u_impact=self.p.impact, u_glow=self.p.glow, u_tilt=self.p.tilt,
              u_orb=tuple(self.orb), u_kick_wave=(self.kick_wave, self.kick_power), u_drop_wave=self.drop_wave, u_step=min(self.dt, 1 / 20))
        self.sim.run(self.state.dst)
        self.state.swap()
        h, look = self.state.src.texs
        self.spread.tex(u_state=h, u_look=look).run(self.soft)

        light = normalize((0.85, 0.62, -0.45))
        vp = self.shadow.begin(light, center=(0, 0, 0), radius=12.5)
        g.state(depth=True)
        self.depth.set(u_vp=vp).tex(u_state=h, u_look=look)
        self.casters.draw(self.depth)

        orb = dict(u_orb=tuple(self.orb), u_orb_power=self.p.orb * 1.6, u_kick=self.kick)
        self.back.run(target, **orb)
        g.state(depth=True, cull=True)
        self.draw.set(u_light=tuple(light), u_shadow_mat=vp, u_glow=self.p.glow, **orb)
        self.draw.tex(u_state=h, u_look=look, u_soft=self.soft, u_shadow=self.shadow.tex)
        # Front to back: hidden sides are rejected before their expensive shading
        d = (self.cells - N / 2 + .5) * PITCH - self.cam.pos[[0, 2]]
        self.blocks.update_instances(self.cells[np.argsort((d * d).sum(1))])
        self.blocks.draw(self.draw)
        if self.p.orb > 0.02:
            g.state(depth=True)
            self.orb_prog.set(**orb)
            self.ball.draw(self.orb_prog)


def _box():
    """Twelve triangles are enough to cast a shadow."""
    p = np.array([(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)], "f4")
    f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return geo.Mesh(p, p, np.zeros((8, 2), "f4"), np.array(f, "u4").reshape(-1))
