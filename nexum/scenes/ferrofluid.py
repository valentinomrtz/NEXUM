"""Ferrofluid: a ball of black magnetic liquid that erupts in Rosensweig spikes.

The spikes are particles that repel each other on the sphere (which is what packs
them hexagonally) and crowd around moving magnetic poles, one per spectrum region.
Each frame they are splatted into a height+gradient cube atlas that both displaces
the mesh and gives exact per-pixel normals."""
import math

import moderngl
import numpy as np

from ..core import geometry
from ..core.mathx import Spring, damp, lerp, smoothstep
from ..core.scene import Param, Scene

SPIKES, NECKS, ORBITERS, FACE = 340, 26, 5, 256


def unit(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


class Ferrofluid(Scene):
    name = "ferrofluid"
    label = "Ferrofluid"
    category = "Models"
    energy = (0.3, 1.0)
    params = (
        Param("spikes", "Spikes", 0.6),
        Param("density", "Density", 0.45),
        Param("magnet", "Magnetism", 0.5),
        Param("drops", "Droplets", 0.5),
        Param("iris", "Iridescence", 0.4),
        Param("backdrop", "Backdrop", 0.5),
    )
    palettes = ("Ultraviolet", "Sunset", "Neon Tokyo", "Ember", "Aurora")
    env = "studio"
    look = dict(bloom=0.10, exposure=1.05)

    def setup(self):
        g = self.gfx
        inst = dict(instances=np.zeros((1, 8)), inst_format="4f 4f", inst_attrs=("i_ball", "i_shape"))
        self.hero = g.mesh(geometry.icosphere(7), **inst)
        self.hero_lo = g.mesh(geometry.icosphere(6), **inst)     # for the reflection
        self.small = g.mesh(geometry.icosphere(4), **inst)
        self.liquid = g.program("scenes/ferrofluid.vert", "scenes/ferrofluid.frag")
        self.splat = g.program("scenes/ferrofluid_splat.vert", "scenes/ferrofluid_splat.frag")
        self.stage = g.fullscreen("scenes/ferrofluid_stage.frag")
        self.field = g.target((FACE * 3, FACE * 2), dtype="f4")
        self.table = self.ctx.texture((SPIKES + NECKS, 2), 4, dtype="f4")
        self.table.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self.resize(self.size)

        rng = np.random.default_rng(4)
        self.P = geometry.fibonacci_sphere(SPIKES)[rng.permutation(SPIKES)]
        self.V = np.zeros_like(self.P)
        self.h, self.hv = np.zeros(SPIKES, "f4"), np.zeros(SPIKES, "f4")
        self.w = np.full(SPIKES, 0.25, "f4")
        self.bands = np.zeros(5)
        self.waves = []                              # [direction, age, strength]
        self.last_kick = self.last_drop = self.hit = 0.0
        self.burst = 99.0                            # seconds since the drop
        self.drop_dir = unit(rng.normal(size=(NECKS, 3)) * (1, 0.8, 1) + (0, 0.25, 0))
        self.drop_reach, self.drop_size = rng.uniform(0.7, 2.3, NECKS), rng.uniform(0.07, 0.23, NECKS)
        self.punch, self.recoil = Spring(0, 90, 11), Spring(0, 60, 7)

    def resize(self, size):
        self.mirror = self.gfx.target((size[0] // 2, size[1] // 2), depth=True)
        self.mirror.tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)

    # -- simulation ----------------------------------------------------------
    def update(self, a, flow):
        dt = min(a.dt, 0.05)
        yaw = flow * 0.10
        self.cam.near, self.cam.far = 0.5, 60
        self._events(a, dt, yaw)
        for i, part in enumerate(np.array_split(a.spectrum, 5)):
            self.bands[i] = damp(self.bands[i], min(1.0, 1.5 * float(part.mean())), 9, dt)
        self._poles(a, flow, yaw)
        self._pack(a, dt)
        self._droplets(a, flow)

        k = self.punch.step(0.5 * a.kick + 1.6 * a.drop, a.dt)
        self.cam.fov = 34 - 1.0 * k + 3 * a.buildup
        self.cam.orbit(yaw, 0.09 + 0.04 * math.sin(flow * 0.17), 6.9 - 0.6 * a.buildup - 0.12 * k,
                       (0, -0.33, 0))
        self.cam.up = (0.05 * math.sin(flow * 0.13), 1, 0)

    def _events(self, a, dt, yaw):
        if a.kick > self.last_kick + 0.3:
            i = len(self.waves)
            ang = yaw + 2.4 * math.sin(a.beat_count * 2.4 + i)
            d = unit(np.array([math.sin(ang), math.cos(a.beat_count * 1.7), math.cos(ang)]))
            self.waves = self.waves[-3:] + [[d, 0.0, float(a.kick)]]
        if a.drop > self.last_drop + 0.3:
            self.burst = 0.0
        self.last_kick, self.last_drop = a.kick, a.drop
        self.hit = damp(self.hit, a.kick, 28 if a.kick > self.hit else 12, dt)
        self.burst += dt
        for w in self.waves:
            w[1] += dt

    def _poles(self, a, flow, yaw):
        i = np.arange(5)
        az = yaw + np.array([-1.05, 0.95, 0.15, -2.4, 2.5]) + 0.55 * np.sin(flow * (0.21 + 0.05 * i) + i * 2.1)
        el = np.array([0.55, -0.35, -0.75, 0.1, 0.7]) + 0.5 * np.sin(flow * (0.17 + 0.04 * i) + i * 1.3)
        self.poles = np.stack([np.sin(az) * np.cos(el), np.sin(el), np.cos(az) * np.cos(el)], -1)
        # pull: a pole gathers liquid even when its band is quiet, less so in a breakdown
        self.pull = (0.25 + 0.45 * a.energy) + self.bands * 0.8 + 0.25 * a.buildup

    def _pack(self, a, dt):
        P, n = self.P, lerp(130, SPIKES, self.p.density)
        on = np.clip((n - np.arange(SPIKES)) / 12, 0, 1).astype("f4")
        spacing = math.sqrt(14.5 / n)
        near = P @ P.T
        np.fill_diagonal(near, -1)
        dist = np.sqrt(np.maximum(2 - 2 * near, 1e-5))
        # neighbours push within 1.7 spacings; the residual crystalises into a hexagonal lattice
        f = np.maximum(1 - dist / (1.7 * spacing), 0) ** 2 / dist * on
        F = (f.sum(1, keepdims=True) * P - f @ P) * 1.5
        reach = P @ self.poles.T.astype("f4")
        kappa = lerp(1.2, 6.5, self.p.magnet)
        g = np.exp(kappa * (reach - 1)) * self.pull
        F += g @ self.poles * 0.42 * (0.4 + self.p.magnet)
        ax = np.array([0.3, 1, 0.2]) * (0.05 + 0.12 * a.energy)
        F += np.cross(ax, P)
        F -= P * (F * P).sum(1, keepdims=True)
        self.V += (F - self.V) * (1 - math.exp(-7 * dt))
        self.P = unit(P + self.V * dt).astype("f4")

        # heights: concentrated near the poles, plus shockwaves, plus the drop
        conc = 1 - np.prod(1 - np.clip(g * 0.8, 0, 0.95), axis=1)
        conc = np.clip((conc - 0.18) / 0.62, 0, 1)
        conc = conc * conc * (3 - 2 * conc)
        level = (np.exp(5 * (reach - 1)) * self.bands).sum(1)
        amp = smoothstep(0.0, 1.0, 0.2 + a.energy) * 0.42 * conc + 0.50 * level * conc
        for d, age, s in self.waves:
            x = np.arccos(np.clip(P @ d, -1, 1)) - 3.4 * age
            amp += 0.26 * s * np.exp(-(x / 0.33) ** 2) * math.exp(-1.1 * age)
        blast = math.exp(-self.burst * 1.3)
        amp += 0.34 * blast + 0.10 * a.buildup * (0.5 + 0.5 * a.snare)
        target = amp * on * 1.7 * self.p.spikes
        for _ in range(2):
            self.hv += (240 * (target - self.h) - 17 * self.hv) * dt / 2
            self.h += self.hv * dt / 2
        gap = dist.min(1)
        self.w += (np.clip(gap, 0.6 * spacing, 1.5 * spacing) - self.w) * (1 - math.exp(-6 * dt))

    def _droplets(self, a, flow):
        # satellites thrown by the drop: out and back on eased arcs, spiralling
        T = 1.5 + 0.9 * self.drop_reach
        u = np.clip(self.burst / T, 0, 1)
        arc = 4 * u * (1 - u)
        r = 0.55 + arc * (0.55 + self.drop_reach) * (0.5 + self.p.drops)
        ang = self.burst * 0.5
        d = self.drop_dir @ np.array([[math.cos(ang), 0, -math.sin(ang)], [0, 1, 0], [math.sin(ang), 0, math.cos(ang)]])
        speed = np.abs(1 - 2 * u) * (0.55 + self.drop_reach)
        x = np.maximum(r - 0.95, 0)
        neck = np.where(u < 1, x * np.clip(1 - x / 0.8, 0, 1) * 1.6, 0)
        self.recoil.step(float((self.drop_size ** 3 * (r > 1)).sum()) * 6, a.dt)
        bob = 0.05 * math.sin(flow * 0.5)
        self.center = np.array([0, bob, 0])
        self.radius = 1.0 - 0.45 * min(0.4, self.recoil.x) + 0.03 * self.hit
        size = self.drop_size * np.clip(arc * 6, 0, 1)
        balls = np.concatenate([self.center + d * r[:, None], size[:, None], d * (speed * 0.35)[:, None],
                                np.full((NECKS, 1), 0.04)], 1)
        # a few permanent moons whose size follows the energy
        i = np.arange(ORBITERS)
        an = flow * (0.28 + 0.05 * i) + i * 2.6
        tilt = 0.55 * np.sin(i * 2.2 + flow * 0.1)
        rad = 1.75 + 0.28 * np.sin(i * 1.9) + 0.25 * a.energy
        orb = np.stack([np.cos(an) * rad, np.sin(an) * tilt * rad, np.sin(an) * rad], -1)
        os = (0.06 + 0.05 * np.sin(i * 3.1) ** 2) * (0.5 + 0.8 * a.energy + 0.3 * self.bands) * min(1, self.p.drops * 2)
        moons = np.concatenate([self.center + orb, os[:, None], np.zeros((ORBITERS, 3)), np.full((ORBITERS, 1), 0.04)], 1)
        balls = np.concatenate([balls, moons])
        self.balls = balls[balls[:, 3] > 1e-3]
        tab = np.zeros((2, SPIKES + NECKS, 4), "f4")
        tab[0, :SPIKES, :3], tab[0, :SPIKES, 3] = self.P, np.maximum(self.h, 0)
        tab[1, :SPIKES, 0], tab[1, :SPIKES, 1] = self.w * 1.25, 0.05
        tab[0, SPIKES:, :3], tab[0, SPIKES:, 3] = d, neck
        tab[1, SPIKES:, 0], tab[1, SPIKES:, 1] = 0.16 + self.drop_size, 0.25
        self.table.write(tab.tobytes())

    # -- drawing -------------------------------------------------------------
    def _bake(self):
        g, ctx = self.gfx, self.ctx
        self.field.use()
        self.field.fbo.viewport = (0, 0, FACE * 3, FACE * 2)
        self.field.clear(0, 0, 0, 0)
        g.state(depth=False, blend="add")
        self.splat.tex(u_spikes=self.table)
        for f in range(6):
            self.field.fbo.viewport = (f % 3 * FACE, f // 3 * FACE, FACE, FACE)
            self.splat.set(u_face=f)
            g.instanced(self.splat, 4, SPIKES + NECKS, mode=moderngl.TRIANGLE_STRIP)
        ctx.disable(moderngl.BLEND)

    def _liquid(self, mirror):
        self.gfx.state(depth=True)
        self.liquid.set(u_mirror=float(mirror)).tex(u_field=self.field)
        (self.hero_lo if mirror else self.hero).draw(self.liquid)
        self.small.draw(self.liquid)

    def render(self, target):
        self._bake()
        for m in (self.hero, self.hero_lo):
            m.update_instances([[*self.center, self.radius, 0, 0, 0, 1]])
        self.small.update_instances(self.balls if len(self.balls) else np.zeros((1, 8)))
        rip = np.zeros((4, 4), "f4")
        for i, (_, age, s) in enumerate(self.waves[-4:]):
            rip[i, :2] = 0.3 + age * 2.6, s * math.exp(-age * 1.2) * smoothstep(0, 0.12, age)
        u = dict(u_hit=self.hit, u_backdrop=self.p.backdrop, u_iris=self.p.iris, u_hero=(*self.center, self.radius),
                 u_ripples=rip.T,  # square arrays are transposed by Shader.set
                 u_poles=np.concatenate([self.poles, self.pull[:, None]], 1), u_wobble=0.018)
        self.liquid.set(**u)
        self.mirror.use()
        self.mirror.clear(0, 0, 0, 0)
        self._liquid(True)
        self.mirror.tex.build_mipmaps()
        self.mirror.tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        self.stage.tex(u_mirrored=self.mirror).run(target, **u)
        target.use()
        self._liquid(False)
