"""Mirrorball: thousands of real mirrors, and the light they throw around a velvet tent."""
import math

import moderngl
import numpy as np

from ..core.geometry import Mesh, flat_shaded, grid, icosphere, lathe
from ..core.mathx import Spring, damp, smoothstep
from ..core.scene import Param, Scene
from .bunker import smoke_volume

BALL, RADIUS = np.array([0.0, 3.7, 0.0]), 2.35
ROWS, SAT_ROWS, SATS = 54, 20, 7
SHAFTS, PINSPOTS = 220, 4


def tile_mesh():
    """Unit mirror tile facing +Z: flat face, polished bevel, dark sides and back."""
    ring = lambda h, z: np.array([(-h, -h, z), (h, -h, z), (h, h, z), (-h, h, z)], "f4")
    p = np.concatenate([ring(.84, .10), ring(.98, 0.0), ring(.98, -.35)])
    f = [(0, 1, 2), (0, 2, 3), (8, 10, 9), (8, 11, 10)]
    for a in (0, 4):
        for k in range(4):
            n = (k + 1) % 4
            f += [(a + 4 + k, a + 4 + n, a + n), (a + 4 + k, a + n, a + k)]
    return flat_shaded(Mesh(p, p, p[:, :2] * .5 + .5, np.array(f, "u4").reshape(-1)))


def tiles(rows, ball):
    """(row, column, rows, ball) of every tile; the shader turns that into a direction."""
    th = (np.arange(rows) + 0.5) * math.pi / rows
    n = np.maximum(1, np.floor(2 * rows * np.sin(th) + 0.5)).astype(int)
    return np.array([(r, c, rows, ball) for r in range(rows) for c in range(n[r])], "f4")


def strip(nu, nv):
    u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij")
    p = np.stack([u, v, 0 * u], -1).reshape(-1, 3).astype("f4")
    return Mesh(p, p, p[:, :2], grid(nu, nv))


class Mirrorball(Scene):
    name = "mirrorball"
    label = "Mirrorball"
    category = "Models"
    energy = (0.15, 0.85)
    params = (
        Param("spots", "Light spots", 0.6),
        Param("shafts", "Light shafts", 0.55),
        Param("ribbons", "Ribbons", 0.6),
        Param("flip", "Tile waves", 0.6),
        Param("spin", "Spin", 0.45),
    )
    palettes = ("Sunset", "Gold Noir", "Toxic Rose", "Ultraviolet")
    env = "studio"
    env_intensity = 0.9
    look = dict(bloom=0.17, exposure=1.05, vignette=0.45)
    dof = dict(aperture=0.45)

    def setup(self):
        g = self.gfx
        self.smoke = smoke_volume(g)
        self.tile = g.program("scenes/mirrorball.vert", "scenes/mirrorball.frag")
        self.room = g.program("scenes/mirrorball_room.vert", "scenes/mirrorball_room.frag")
        self.floor = g.program("scenes/mirrorball_room.vert", "scenes/mirrorball_room.frag", defines={"FLOOR": 1})
        self.beam = g.program("scenes/mirrorball_beam.vert", "scenes/mirrorball_beam.frag")
        self.ribbon = g.program("scenes/mirrorball_ribbon.vert", "scenes/mirrorball_ribbon.frag")
        self.core = g.program("scenes/mirrorball_core.vert", "scenes/mirrorball_core.frag")
        inst = np.concatenate([tiles(ROWS, 0)] + [tiles(SAT_ROWS, i + 1) for i in range(SATS)])
        self.tiles = g.mesh(tile_mesh(), instances=inst, inst_format="4f", inst_attrs=("in_i",))
        self.tent = g.mesh(strip(520, 60))
        self.band = g.mesh(strip(360, 10), instances=[[k] for k in range(3)], inst_format="1f", inst_attrs=("in_k",))
        self.cores = g.mesh(icosphere(4), instances=[[k] for k in range(SATS + 1)], inst_format="1f", inst_attrs=("in_k",))
        cap = [(.0, 9), (.035, 9), (.035, .30), (.12, .28), (.12, .16), (.42, .12), (.46, .02), (.46, -.12)]
        self.cap = g.mesh(lathe(cap[::-1], 40), instances=[[-1]], inst_format="1f", inst_attrs=("in_k",))

        self.angle = 0.0
        self.since, self.last_drop = 99.0, 0.0
        self.presence = 0.0
        self.flips = np.zeros(2)
        self.beat = -1
        self.punch, self.lift = Spring(0, 120, 12), Spring(0, 30, 7)
        self.sparkle = 0.0

    def update(self, a, flow):
        self.presence = max(damp(self.presence, 0, 1.4, a.dt), min(1.0, a.kick * 1.05))
        k = self.punch.step(a.kick * self.presence, a.dt)
        self.sparkle = max(a.hat, damp(self.sparkle, 0, 7, a.dt))
        self.since += a.dt
        if a.drop > 0.8 and self.last_drop <= 0.8:
            self.since = 0.0
        self.last_drop = a.drop
        # Shatter fast, hang in the air, then gather again.
        t = self.since
        burst = (1 - math.exp(-t * 4.5)) * (1 - smoothstep(2.6, 5.6, t)) if t < 6 else 0.0
        charge = smoothstep(0.1, 1.0, a.buildup)
        if a.beat_count != self.beat:                # latch the flip wave so it always completes
            self.beat = a.beat_count
            self.flips = np.array([self.flips[1], 1.0 if self.presence > 0.5 and self.p.flip > 0.02 else 0.0])

        spin = (0.3 + 1.6 * self.p.spin)
        self.angle += a.dt * spin * (0.16 + 0.22 * a.energy + 1.6 * charge ** 2 + 0.3 * burst)
        # Satellites swing round on the off-beat: eased steps half a beat late.
        off = a.beat_count + a.beat_phase + 0.5
        groove = math.floor(off) + (1 - (1 - min(1, (off % 1) * 1.7)) ** 3)
        sats = [(*(BALL + [0, 0.07 * math.sin(flow * 0.7) + 0.12 * k * 0.5, 0]), RADIUS * (1 + 0.035 * k - 0.05 * charge))]
        turns = [self.angle]
        for i in range(SATS):
            q = i / SATS * math.tau
            ang = q + flow * 0.12 + 0.055 * groove
            r = 5.0 + 1.1 * math.sin(i * 2.4 + 1) + 1.0 * burst - 0.9 * charge
            y = 3.7 + 2.1 * math.sin(q * 2 + flow * 0.23) + 0.16 * math.sin((a.beat_count + a.beat_phase) * math.pi + i * 1.3) * self.presence
            sats.append((r * math.sin(ang), y, r * math.cos(ang) * 0.95, (0.42 + 0.22 * ((i * 5) % 3)) * (1 + 0.10 * self.sparkle * (i % 2))))
            turns.append(-self.angle * 1.8 + i)
        self.u = dict(
            u_ball=np.array(sats, "f4").reshape(-1), u_turn=np.array(turns, "f4"),
            u_hero=tuple(float(v) for v in sats[0]), u_hero_turn=self.angle,
            u_burst=(burst, min(t, 9.0), charge, self.sparkle),
            u_wave=(self.flips[0], self.flips[1], self.p.flip, self.presence),
            u_amt=(self.p.spots, self.p.shafts, self.p.ribbons, 0.55 + 0.45 * a.energy))
        r = self.lift.step(burst, a.dt)
        c = self.cam
        c.fov = 50 - 2.5 * k + 7 * r - 5 * charge
        c.far = 60.0
        yaw = flow * 0.045
        c.pos = np.array([9.0 * math.sin(yaw), 2.5 + 0.8 * math.sin(flow * 0.08), 9.0 * math.cos(yaw)])
        c.target = np.array([0.0, 3.35 + 0.1 * math.sin(flow * 0.11), 0.0])
        c.up = (0.05 * math.sin(flow * 0.07), 1, 0)
        self.focus = 9.0 - RADIUS * 0.8

    def _world(self, flip):
        g = self.gfx
        for sh in (self.tile, self.room, self.beam, self.ribbon, self.core):
            sh.set(u_flip=flip)
        g.state(depth=True)
        self.tent.draw(self.room)
        self.cores.draw(self.core)
        self.cap.draw(self.core)
        self.tiles.draw(self.tile)
        if self.p.ribbons > 0.02:
            self.band.draw(self.ribbon)
        g.state(depth=True, blend="add", depth_write=False)
        g.instanced(self.beam, 6, SHAFTS + PINSPOTS)

    def render(self, target):
        g = self.gfx
        for sh in (self.tile, self.room, self.floor, self.beam, self.ribbon, self.core):
            sh.set(**self.u)
            sh.tex(u_smoke=self.smoke)
        self._world(-1.0)
        g.state(depth=True, blend="premul")
        g.points(self.floor, 6, mode=moderngl.TRIANGLES)
        self._world(1.0)
