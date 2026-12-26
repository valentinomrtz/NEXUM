"""Morphogenesis: a quarter of a million particles that become a skull, a rose, a galaxy..."""
import math

import moderngl
import numpy as np

from ..core.mathx import Spring, damp, rotate, scale, smoothstep, translate
from ..core.scene import Param, Scene

SIDE = 512                 # SIDE^2 particles
MODELS = ("Skull", "Torus knot", "DNA", "Rose", "Heart", "Galaxy", "Nautilus", "Tree")
#            sway, spin (radians, radians per flow unit)
MOTION = ((.55, 0), (.3, .16), (.45, 0), (.5, .05), (.5, 0), (.25, .10), (.4, 0), (.3, .12))
LIGHT = np.array([-.80, .62, .42])


def curl_volume(n=32, seed=5):
    """Tileable divergence-free velocity field (n^3, RGBA)."""
    rng = np.random.default_rng(seed)
    f = np.fft.fftfreq(n) * n
    k2 = f[:, None, None] ** 2 + f[None, :, None] ** 2 + f[None, None, :] ** 2
    band = np.exp(-(k2 - 6) ** 2 / 40) + .22 * np.exp(-(k2 - 40) ** 2 / 500)
    pot = [np.fft.ifftn(np.fft.fftn(rng.normal(size=(n, n, n))) * band).real for _ in range(3)]
    d = lambda a, ax: np.roll(a, -1, ax) - np.roll(a, 1, ax)           # axes are (z, y, x)
    v = np.stack([d(pot[2], 1) - d(pot[1], 0), d(pot[0], 0) - d(pot[2], 2), d(pot[1], 2) - d(pot[0], 1)], -1)
    v /= np.sqrt((v ** 2).sum(-1).mean())
    return np.concatenate([v, pot[0][..., None] / pot[0].std()], -1).astype("f4")


class Morph(Scene):
    name = "morph"
    label = "Morphogenesis"
    category = "Particles"
    energy = (0.1, 1.0)
    params = (
        Param("model", "Model", 0.0),
        Param("chaos", "Turbulence", 0.45),
        Param("size", "Particle size", 0.45),
        Param("glow", "Glow", 0.5),
        Param("zoom", "Zoom", 0.5),
    )
    palettes = ("Ultraviolet", "Toxic Rose", "Aurora")
    env = "studio"
    look = dict(bloom=0.12, exposure=1.05)
    dof = dict(aperture=0.30)

    def setup(self):
        g = self.gfx
        self.bake = g.fullscreen("scenes/morph_bake.frag")
        self.models = [g.target((SIDE, SIDE), dtype="f4", count=2) for _ in MODELS]
        for i, t in enumerate(self.models):
            self._nearest(t)
        self.baked = [0] * len(MODELS)        # rows done so far
        self.sim = g.fullscreen("scenes/morph_sim.frag")
        self.backdrop = g.fullscreen("scenes/morph_back.frag")
        self.dots = g.program("scenes/morph_dot.vert", "scenes/morph_dot.frag")
        self.caster = g.program("scenes/morph_dot.vert", "scenes/morph_dot.frag", defines={"SHADOW": 1})
        self.sparks = g.program("scenes/morph_dot.vert", "scenes/morph_dot.frag", defines={"SPARK": 1})
        self.shadow = g.shadow_map(1024)
        self.state = g.pingpong((SIDE, SIDE), dtype="f4", count=2)
        self._nearest(self.state.src)
        self._nearest(self.state.dst)
        n = 32
        self.curl = self.ctx.texture3d((n, n, n), 4, curl_volume(n).tobytes(), dtype="f4")
        self.curl.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.reset, self.auto, self.last_slot, self.knob = True, 0, None, 0
        self.src = self.dst = 0
        self.t = 1.0                          # morph progress
        self.calm = 1.0                       # 0 while an explosion is still flying
        self.prev_kick = self.prev_drop = self.impulse = self.blast = 0.0
        self.beat, self.punch, self.yaw = Spring(0, 110, 11), Spring(0, 60, 9), 0.0
        self.turb = 0.0
        self.curl_t = 0.0
        self.m_src = self.m_dst = np.eye(4)

    @staticmethod
    def _nearest(target):
        for t in target.texs:
            t.filter = (moderngl.NEAREST, moderngl.NEAREST)

    def _go(self, model):
        if model != self.dst:
            if self.t > .5:
                self.src = self.dst
            self.dst, self.t = model, 0.0

    def _matrix(self, i, flow, s):
        sway, spin = MOTION[i]
        yaw = sway * math.sin(flow * .23) + (spin * flow) % (2 * math.pi)
        return rotate((1, 0, 0), .10 * math.sin(flow * .17)) @ rotate((0, 1, 0), yaw) @ scale(s)

    def update(self, a, flow):
        n = len(MODELS)
        knob = int(self.values["model"] * (n - .01))
        slot = a.beat_count // 32                       # a new model every 8 bars...
        dropped = a.drop > self.prev_drop + .3          # ...and on every drop
        if self.reset:
            self.knob = self.src = self.dst = knob
        elif knob != self.knob:
            self.knob, self.auto = knob, 0
            self._go(knob)
        elif slot != self.last_slot or dropped:
            self.auto += 1
            self._go((self.knob + self.auto) % n)
        self.last_slot = slot
        hit = a.kick > self.prev_kick + .25
        self.impulse = a.kick * (.25 + 1.5 * self.p.chaos) if hit else 0.0
        self.blast = 1.0 if dropped else 0.0
        self.prev_kick, self.prev_drop = a.kick, a.drop
        if dropped:
            self.calm = 0.0
        self.calm = min(1.0, self.calm + a.dt / 1.6)
        self.t = min(1.0, self.t + a.dt / 2.6)
        self.turb = damp(self.turb, (.10 + .30 * a.mid + 1.1 * a.buildup) * (.2 + 1.6 * self.p.chaos), 4, a.dt)
        self.curl_t += a.dt * (.05 + .10 * a.energy)
        k, d = self.beat.step(a.kick, a.dt), self.punch.step(a.drop, a.dt)
        s = 1 + .045 * k + .03 * a.bass
        self.m_src, self.m_dst = self._matrix(self.src, flow, s), self._matrix(self.dst, flow, s)
        dist = 5.1 - 1.5 * self.p.zoom - .22 * a.buildup + .7 * d + .12 * math.sin(flow * .13)
        self.cam.fov = 38 - 1.5 * k
        self.cam.orbit(.35 * math.sin(flow * .10), .10 + .12 * math.sin(flow * .14), dist, (0, .02, 0))
        self.focus = dist - .6

    def _bake(self, i, rows):
        """Sample some more rows of a model; spread over frames so that nothing ever hitches."""
        t, y = self.models[i], self.baked[i]
        if y < SIDE:
            t.fbo.scissor = (0, y, SIDE, min(rows, SIDE - y))
            self.bake.run(t, u_model=i)
            t.fbo.scissor = None
            self.baked[i] = min(SIDE, y + rows)

    def _draw(self, shader, n, **u):
        shader.set(u_side=SIDE, u_size=.6 + .9 * self.p.size, u_glow=self.p.glow, u_blend=self.t, **u)
        shader.tex(u_pos=self.state.src.texs[0], u_vel=self.state.src.texs[1],
                   u_na=self.models[self.src].texs[1], u_nb=self.models[self.dst].texs[1], u_shadow=self.shadow.tex)
        self.gfx.points(shader, n)

    def render(self, target):
        g, n = self.gfx, SIDE * SIDE
        self._bake(self.src, SIDE)
        self._bake(self.dst, SIDE)
        todo = [i for i in range(len(MODELS)) if self.baked[i] < SIDE]
        if todo:                               # the next one in line first
            self._bake(min(todo, key=lambda i: (i - self.dst) % len(MODELS)), SIDE // 16)
        A, B = self.models[self.src], self.models[self.dst]
        m = dict(u_ma=self.m_src, u_mb=self.m_dst)
        self.sim.tex(u_pos=self.state.src.texs[0], u_vel=self.state.src.texs[1], u_a=A.texs[0], u_b=B.texs[0],
                     u_nb=B.texs[1], u_curl=self.curl)
        self.sim.run(self.state.dst, u_reset=self.reset, u_blend=self.t, u_impulse=self.impulse, u_blast=self.blast,
                     u_calm=smoothstep(.25, 1, self.calm), u_turb=self.turb, u_curl_t=self.curl_t, **m)
        self.state.swap()
        self.reset = False

        light = self.shadow.begin(LIGHT, (0, 0, 0), 2.3)
        g.state(depth=True)
        self._draw(self.caster, n, u_light_vp=light, **m)
        target.use()
        self.backdrop.run(target)
        g.state(depth=True)
        self._draw(self.dots, n, u_shadow_mat=light, u_light=LIGHT / np.linalg.norm(LIGHT), **m)
        g.state(depth=True, blend="add", depth_write=False)
        self._draw(self.sparks, n // 10, u_shadow_mat=light, u_light=LIGHT / np.linalg.norm(LIGHT), **m)
