"""Liquid Chrome: heavy mercury blobs that merge, stretch and split in slow motion."""
import math

import numpy as np

from ..core import geometry
from ..core.mathx import Spring, damp, lerp
from ..core.scene import Param, Scene

N = 16


class Chrome(Scene):
    name = "chrome"
    label = "Liquid Chrome"
    category = "Liquid"
    energy = (0.1, 0.9)
    params = (
        Param("mass", "Mass", 0.5),
        Param("split", "Split", 0.5),
        Param("ripple", "Ripples", 0.45),
        Param("iris", "Iridescence", 0.55),
        Param("backdrop", "Backdrop", 0.5),
    )
    palettes = ("Neon Tokyo", "Gold Noir", "Ultraviolet", "Sunset")
    env = "studio"
    msaa = False
    render_scale = 1.0
    look = dict(bloom=0.09, exposure=1.0)

    def setup(self):
        self.view = self.gfx.fullscreen("scenes/chrome.frag")
        rng = np.random.default_rng(11)
        self.radii = np.concatenate([[0.62], np.sort(0.13 + 0.31 * rng.random(N - 1) ** 1.4)[::-1]])
        self.freq = rng.uniform(0.16, 0.42, (N, 3)) * np.where(rng.random((N, 3)) > 0.5, 1, -1)
        self.phase = rng.uniform(0, 2 * np.pi, (N, 3))
        self.reach = np.concatenate([[0.12], rng.uniform(0.65, 1.15, N - 1)])[:, None] * (1.45, 0.66, 0.6)
        fan = geometry.fibonacci_sphere(N) * (1.25, 0.72, 0.45)
        self.fan = fan[np.argsort(fan[:, 0])]
        self.vel = np.zeros((N, 3))
        self.bands = np.zeros(N)
        self.spread, self.mid = 0.4, 0.0
        self.punch = Spring(0, 80, 11)
        self.shock, self.shock_age, self.shock_amp = np.zeros(3), 9.0, 0.0
        self.last_kick = self.last_drop = self.hit = 0.0
        self.pos = self._goal(0.0)

    def _goal(self, flow):
        return np.sin(flow * self.freq + self.phase) * self.reach * self.spread

    def update(self, a, flow):
        dt = min(a.dt, 0.05)
        self.spread = damp(self.spread, lerp(0.45, 1.5, self.p.split) * (0.45 + 0.75 * a.energy) * (1 - 0.35 * a.buildup), 1.5, dt)
        for i, part in enumerate(np.array_split(a.spectrum, N)):
            self.bands[i] = damp(self.bands[i], float(part.mean()), 8, dt)

        out = self.pos / (np.linalg.norm(self.pos, axis=1, keepdims=True) + 0.15)
        light = (0.45 / self.radii)[:, None] ** 0.7           # small drops react more than heavy ones
        if a.kick > self.last_kick + 0.3:
            self.vel += out * light * 0.6 * a.kick
            self.shock, self.shock_age, self.shock_amp = self.pos[a.beat_count % 3].copy(), 0.0, a.kick
        if a.drop > self.last_drop + 0.3:
            # spread the burst over the frame: blobs keep their left-to-right order
            away = self.fan[np.argsort(np.argsort(self.pos[:, 0]))]
            self.vel += (0.35 * out + away) * light * 5.4
        self.last_kick, self.last_drop = a.kick, a.drop
        self.hit = damp(self.hit, a.kick, 28 if a.kick > self.hit else 12, dt)
        self.mid = damp(self.mid, a.mid, 6, dt)
        self.shock_age += dt
        for _ in range(3):
            h = dt / 3
            self.vel += (7.0 * (self._goal(flow) - self.pos) - 3.0 * self.vel) * h
            self.pos += self.vel * h

        r = self.radii * lerp(0.72, 1.28, self.p.mass) * (1 + 0.35 * self.bands)
        r[0] *= 1 + 0.12 * self.hit
        self.blobs = np.concatenate([self.pos, r[:, None]], 1)
        self.bound = (0.0, 0.0, 0.0, float((np.linalg.norm(self.pos, axis=1) + r).max()) + 0.45)

        k = self.punch.step(0.5 * a.kick + 1.5 * a.drop, a.dt)
        self.cam.fov = 36 - 0.9 * k + 2 * a.buildup
        self.cam.orbit(flow * 0.07, 0.12 * math.sin(flow * 0.11), 4.4 - 0.5 * a.buildup, (0, 0, 0))
        self.cam.up = (0.09 * math.sin(flow * 0.09), 1, 0)
        self.audio = a

    def render(self, target):
        a = self.audio
        age = self.shock_age
        self.view.run(
            target, u_hit=self.hit, u_blobs=self.blobs, u_bound=self.bound, u_melt=0.15,
            u_shock=(*self.shock, 0.2 + 2.1 * age), u_shock_amp=0.011 * self.shock_amp * min(1, age * 12) * math.exp(-2.2 * age),
            u_ripple=self.p.ripple * (0.25 + 1.6 * self.mid) * 1.1, u_iris=self.p.iris, u_backdrop=self.p.backdrop,
            u_tilt=0.35 * math.sin(a.time * 0.05))
