"""Bloom: a monumental alien flower that breathes with the bass and bursts open on the drop."""
import math

import numpy as np

from ..core import geometry
from ..core.mathx import Spring, damp, smoothstep
from ..core.scene import Param, Scene

PETALS, SEPALS, FILAMENTS, LOOSE, POLLEN = 170, 13, 620, 100, 7000


class Bloom(Scene):
    name = "bloom"
    label = "Bloom"
    category = "Models"
    energy = (0.0, 0.9)
    params = (
        Param("open", "Open", 0.5),
        Param("width", "Petal width", 0.5),
        Param("ripple", "Ripple", 0.55),
        Param("translucency", "Inner light", 0.55),
        Param("veins", "Veins", 0.5),
        Param("pollen", "Pollen", 0.5),
    )
    palettes = ("Toxic Rose", "Sunset", "Ultraviolet", "Aurora")
    env = "studio"
    env_intensity = 0.9
    look = dict(bloom=0.12, exposure=1.0, vignette=0.55)
    dof = dict(aperture=0.55)

    def setup(self):
        g = self.gfx
        sheet = lambda nu, nv: g.mesh(geometry.parametric(lambda u, v: np.stack([u * 2 - 1, v, 0 * u], -1), nu, nv))
        self.petal_mesh, self.loose_mesh, self.thread_mesh = sheet(12, 22), sheet(6, 10), sheet(3, 9)
        self.pod_mesh = g.mesh(geometry.icosphere(4))
        self.petals = g.program("scenes/bloom_petal.vert", "scenes/bloom_petal.frag")
        self.loose = g.program("scenes/bloom_petal.vert", "scenes/bloom_petal.frag", defines={"LOOSE": 1})
        self.caster = g.program("scenes/bloom_petal.vert", "void main() {}\n", defines={"SHADOW": 1})
        self.threads = g.program("scenes/bloom_thread.vert", "scenes/bloom_thread.frag")
        self.pod = g.program("scenes/bloom_pod.vert", "scenes/bloom_pod.frag")
        self.pollen = g.program("scenes/bloom_pollen.vert", "scenes/bloom_pollen.frag")
        self.bg = g.fullscreen("scenes/bloom_bg.frag")
        self.shadow = g.shadow_map(1024)
        self.opening, self.breath, self.pull = Spring(0.45, 14, 4.6), Spring(0, 60, 9), Spring(0, 26, 6.5)
        self.ages, self.drop_age, self.prev, self.hot = [9.0] * 3, 99.0, (0.0, 0.0), 0.4

    def update(self, a, flow):
        dt = a.dt
        kick0, drop0 = self.prev
        self.prev = (a.kick, a.drop)
        self.ages = [t + dt for t in self.ages]
        self.drop_age += dt
        if a.kick > kick0 + 0.25:
            self.ages = [0.0] + self.ages[:2]
        if a.drop > drop0 + 0.3:
            self.drop_age = 0.0
        self.hot = damp(self.hot, a.energy, 1.4, dt)

        burst = smoothstep(5.0, 2.0, self.drop_age) if self.drop_age > 2 else 1.0
        burst *= self.drop_age < 5
        # Bud in the breakdown, clenched further by the build-up, wide open at peak time.
        goal = 0.10 + 0.72 * smoothstep(0.15, 0.95, self.hot) - 0.16 * a.buildup + 0.5 * (self.p.open - 0.5) + 0.48 * burst
        self.opening.k = 60 if self.drop_age < 1.0 else 14
        self.opening.c = 9 if self.drop_age < 1.0 else 5
        self.open_x = self.opening.step(goal, dt) + 0.10 * self.breath.step(a.bass, dt)

        pull = self.pull.step(1.0 if self.drop_age < 1.6 else 0.0, dt)
        yaw = flow * 0.13
        pitch = 0.80 + 0.26 * math.sin(flow * 0.09 + 0.4) + 0.12 * smoothstep(0.4, 0.9, self.hot)
        self.dist = 5.6 + 1.5 * smoothstep(0.2, 1.0, self.open_x) - 0.6 * a.buildup + 0.9 * pull
        self.cam.fov = 42
        self.cam.orbit(yaw, pitch, self.dist, (0.12 * math.sin(flow * 0.11), 0.62 - 0.30 * self.open_x, 0))
        self.cam.up = (0.12 * math.sin(flow * 0.07), 1, 0)
        self.cam.near, self.cam.far = 0.2, 40.0
        self.focus = damp(self.focus, self.dist - 0.75, 3.0, dt)

    def render(self, target):
        g, p = self.gfx, self.p
        u = dict(u_open=max(0.0, self.open_x), u_width=p.width, u_ripple=p.ripple, u_inner=p.translucency, u_veins=p.veins,
                 u_pollen=p.pollen, u_ages=tuple(min(t, 9.0) for t in self.ages), u_drop_age=min(self.drop_age, 60.0),
                 u_hot=self.hot, u_count=(PETALS, SEPALS, FILAMENTS, LOOSE))
        light = np.array([0.55, 1.0, 0.35])
        m = self.shadow.begin(light, radius=3.4)
        self.caster.set(u_light=m, **u)
        self.petal_mesh.draw(self.caster, PETALS + SEPALS)

        target.use()
        self.bg.run(target, **u)
        g.state(depth=True)
        u.update(u_shadow_mat=m, u_key=light / np.linalg.norm(light))
        self.petals.set(**u).tex(u_shadow=self.shadow.tex)
        self.petal_mesh.draw(self.petals, PETALS + SEPALS)
        self.loose.set(**u).tex(u_shadow=self.shadow.tex)
        self.loose_mesh.draw(self.loose, LOOSE)
        self.pod.set(**u)
        self.pod_mesh.draw(self.pod)
        self.threads.set(**u)
        self.thread_mesh.draw(self.threads, FILAMENTS)
        g.state(depth=True, blend="add", depth_write=False)
        self.pollen.set(**u)
        g.points(self.pollen, POLLEN)
        g.state(depth=True)
