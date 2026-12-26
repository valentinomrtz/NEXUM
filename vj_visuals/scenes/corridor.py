"""Hyperdrive: endless flight down a monumental machine tunnel.

The tunnel is built straight along -Z and only bent when projected, so lighting and
reflections can use the exact octagon while the camera sees curves and rolls."""
import math

import numpy as np

from ..core import geometry as geo
from ..core.mathx import Spring, damp, rotate, scale, smoothstep, translate
from ..core.scene import Param, Scene

HULL, STEEL, TINT, STRIP, RINGLIGHT, WINDOW, FLOOR, SCREEN = range(8)
LENGTH, SEGMENTS, WRAP = 8.0, 34, 768         # metres per segment, segments drawn, segments before the pattern repeats
R, FLOOR_Y = 6.0, -4.0                        # octagon apothem, deck height
FACE = 2 * R * math.tan(math.pi / 8)
WALLS = [k * math.pi / 4 for k in range(-1, 6)]     # normals of the 7 faces above the deck


def tag(m, mat, ao=1.0, rnd=0.0, spin=0):
    m.uvs = np.tile(np.array([mat + 0.02 + 0.96 * ao, spin + rnd * 0.99], "f4"), (len(m.positions), 1))
    return m


class Boxes:
    """Thousands of chamfered blocks on a wall: u across, s along the tunnel, h towards the axis."""

    def __init__(self):
        self.rows = []

    def add(self, u0, u1, s0, s1, h0, h1, mat=HULL, ao=1.0, rnd=0.0, ch=0.03):
        self.rows.append((u0, u1, s0, s1, h0, h1, mat, ao, rnd, min(ch, (u1 - u0) * .3, (s1 - s0) * .3, max(h1 - h0, .01) * .6)))

    def mesh(self):
        a = np.array(self.rows)
        u0, u1, s0, s1, h0, h1, mat, ao, rnd, c = a.T
        lo = [(u0, s0), (u1, s0), (u1, s1), (u0, s1)]
        hi = [(u0 + c, s0 + c), (u1 - c, s0 + c), (u1 - c, s1 - c), (u0 + c, s1 - c)]
        ring = lambda q, h: np.stack([np.stack([u, h, -s], -1) for u, s in q], 1)  # noqa: E731
        v = np.concatenate([ring(lo, h0), ring(lo, h1 - c), ring(hi, h1)], 1)      # (n, 12, 3)
        q = [(i + b, (i + 1) % 4 + b, (i + 1) % 4 + b + 4, i + b + 4) for b in (0, 4) for i in range(4)] + [(8, 9, 10, 11)]
        f = np.array([t for a_, b_, c_, d_ in q for t in ((a_, b_, c_), (a_, c_, d_))])
        p = v[:, f.reshape(-1)].reshape(-1, 3)
        t = p.reshape(-1, 3, 3)
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
        uv = np.stack([mat + .02 + .96 * ao, rnd * .99], -1)
        k = f.size
        return geo.Mesh(p.astype("f4"), np.repeat(n, 3, 0).astype("f4"), np.repeat(uv, k, 0).astype("f4"), np.arange(len(p), dtype="u4"))


def on_face(m, a):
    """Move a wall-space mesh (h towards the axis) onto the face whose outward normal is at angle a."""
    return m.transformed(rotate((0, 0, 1), a + math.pi / 2) @ translate(0, -R, 0))


def split(rng, u0, u1, s0, s1, size, out):
    w, d = u1 - u0, s1 - s0
    if max(w, d) < size * rng.uniform(.8, 2.2) or min(w, d) < size * .35:
        out.append((u0, u1, s0, s1))
    elif w > d * rng.uniform(.6, 1.5):
        c = u0 + w * rng.choice((.33, .5, .67))
        split(rng, u0, c, s0, s1, size, out), split(rng, c, u1, s0, s1, size, out)
    else:
        c = s0 + d * rng.choice((.25, .33, .5, .67))
        split(rng, u0, u1, s0, c, size, out), split(rng, u0, u1, c, s1, size, out)


def panel_face(rng, bay=False):
    """One greebled wall panel. `bay` recesses the middle into a lit window bay behind columns."""
    b, half, tiles = Boxes(), FACE / 2 - .22, []
    if bay:
        b.add(-half, half, .8, LENGTH - .8, -1.0, -.6, SCREEN, 1, .5, .001)
        for s in np.linspace(1.5, LENGTH - 1.5, 5):     # shallow: seen at a grazing angle
            b.add(-half, half, s - .06, s + .06, -.6, -.42, HULL, .8)
        for u in (-half, -half * .33, half * .33, half - .16):
            b.add(u, u + .16, .7, LENGTH - .7, -.6, .16, STEEL, .9)
        for s0, s1 in ((.3, .85), (LENGTH - .85, LENGTH - .3)):
            split(rng, -half, half, s0, s1, .6, tiles)
    else:
        split(rng, -half, half, .3, LENGTH - .3, rng.choice((.9, 1.3, 1.7)), tiles)
    for u0, u1, s0, s1 in tiles:
        h, r, g = rng.choice((.04, .1, .18, .3, .5), p=(.3, .3, .2, .13, .07)), rng.random(), .035
        u0, u1, s0, s1 = u0 + g, u1 - g, s0 + g, s1 - g
        w, d = u1 - u0, s1 - s0
        b.add(u0, u1, s0, s1, -.3, h, rng.choice((HULL, STEEL, TINT), p=(.76, .16, .08)), .55 + h * .9, r)
        kind = rng.random()
        if kind < .22 and w > .5 and d > .4:          # louvres
            n = int(d / .11)
            for i in range(n):
                y = s0 + d * (i + .5) / n
                b.add(u0 + w * .15, u1 - w * .15, y - .025, y + .025, h, h + .06, STEEL, .8, r, .01)
        elif kind < .38 and w > .4 and d > .4:        # lit portholes: the scale cue
            nu, ns = max(1, int(w / .22)), max(1, int(d / .16))
            for i in range(nu):
                for j in range(ns):
                    if rng.random() < .45:
                        x, y = u0 + w * (i + .5) / nu, s0 + d * (j + .5) / ns
                        b.add(x - .055, x + .055, y - .022, y + .022, h, h + .012, WINDOW, 1, rng.random(), .001)
        elif kind < .8:                               # surface clutter
            for _ in range(rng.integers(2, 7)):
                cw, cd = w * rng.uniform(.08, .45), d * rng.uniform(.06, .4)
                x, y = rng.uniform(u0, u1 - cw), rng.uniform(s0, s1 - cd)
                b.add(x, x + cw, y, y + cd, h, h + rng.uniform(.03, .22), rng.choice((HULL, STEEL)), .9, rng.random(), .015)
    return b.mesh()


def pipe(x, y, r, mat, s0=0.0, s1=LENGTH, sides=12):
    m = geo.lathe([(r, -s1), (r, -s0)], sides).transformed(rotate((1, 0, 0), math.pi / 2))
    return tag(m.transformed(translate(x, y, 0)), mat, .8)


def wall_module(seed, bays=(), pipes=False):
    rng, parts = np.random.default_rng(seed), []
    for k, a in enumerate(WALLS):
        parts.append(on_face(panel_face(rng, k in bays), a))
    for k in range(8):            # corner spines carrying the light strips
        a = math.pi / 8 + k * math.pi / 4
        c, s = R / math.cos(math.pi / 8) * math.cos(a), R / math.cos(math.pi / 8) * math.sin(a)
        if s < FLOOR_Y:
            continue
        b = Boxes()
        b.add(-.34, .34, 0, LENGTH, -.1, .28, HULL, .8, .3, .1)
        for q in np.arange(.5, LENGTH, 1.0):
            b.add(-.40, .40, q, q + .22, .0, .36, STEEL, .9, .6, .04)
        if k in (0, 1, 2, 3, 4, 7):
            for q in np.arange(0, LENGTH, 1.0):
                b.add(-.07, .07, q - .22, q + .42, .27, .33, STRIP, 1, k / 8, .02)
        parts.append(b.mesh().transformed(translate(c, s, 0) @ rotate((0, 0, 1), a + math.pi / 2)))
    if pipes:
        for sx in (-1, 1):
            for x, y, r in ((4.9, -2.6, .34), (5.15, -1.85, .22), (4.6, -3.3, .24)):
                parts.append(pipe(sx * x, y, r, STEEL if r > .3 else TINT))
                parts += [pipe(sx * x, y, r * 1.22, HULL, q, q + .3) for q in (1.2, 3.9, 6.6)]
        for x, y, r in ((-.9, 5.3, .42), (.1, 5.45, .26), (.85, 5.3, .34)):
            parts.append(pipe(x, y, r, STEEL))
            parts += [pipe(x, y, r * 1.2, TINT, q, q + .25) for q in (.8, 4.4, 7.2)]
    return geo.merge(parts)


def octagon(r_in, r_out, s0, s1, mat, ao=1.0, ch=.06):
    """Octagonal frame between two apothems, cut off below the deck by the floor itself."""
    parts = []
    for k in range(8):
        b = Boxes()
        w = r_out * math.tan(math.pi / 8)
        b.add(-w, w, s0, s1, R - r_out, R - r_in, mat, ao, k / 8, ch)
        parts.append(on_face(b.mesh(), k * math.pi / 4))
    return geo.merge(parts)


def rib_mesh():
    parts = [octagon(5.45, 6.6, -.35, .35, HULL, .9), octagon(5.3, 5.7, -.16, .16, STEEL, 1), octagon(5.24, 5.4, -.05, .05, RINGLIGHT, 1, .01)]
    b = Boxes()
    for u in np.linspace(-1.8, 1.8, 5):
        b.add(u - .16, u + .16, -.42, .42, .3, .66, STEEL, .9, .5, .05)
    return geo.merge(parts + [on_face(b.mesh(), a) for a in WALLS])


def gate_mesh():
    """Monumental gate: triple frame, ring light, buttresses."""
    parts = [octagon(4.75, 6.6, -.9, .9, HULL, .85, .14), octagon(4.55, 5.1, -.5, .5, STEEL, 1, .08), octagon(4.95, 5.4, .86, 1.15, TINT, 1, .05),
             octagon(4.95, 5.4, -1.15, -.86, TINT, 1, .05), octagon(4.47, 4.62, -.2, .2, RINGLIGHT, 1, .02)]
    for a in WALLS:
        b, rng = Boxes(), np.random.default_rng(int(a * 100) % 97)
        for u in np.linspace(-1.5, 1.5, 4):
            b.add(u - .22, u + .22, -1.35, 1.35, .3, 1.05, HULL, .9, .4, .1)
            b.add(u - .05, u + .05, -1.37, 1.37, .5, .95, RINGLIGHT, 1, .2, .01)
        for _ in range(26):
            u, s = rng.uniform(-1.9, 1.7), rng.uniform(-.85, .7)
            b.add(u, u + rng.uniform(.08, .4), s, s + rng.uniform(.05, .3), 1.2, 1.25 + rng.uniform(.02, .14), STEEL, .9, .4, .015)
        parts.append(on_face(b.mesh(), a))
    return geo.merge(parts)


def rotor_mesh():
    """Counter-rotating turbine wheel, turning through slots in the deck."""
    parts = []
    for i in range(16):
        b = Boxes()
        b.add(-.72, .72, 2.6, 5.4, .25, .85, HULL, .9, i / 16, .12)
        b.add(-.42, .42, 3.0, 5.0, .85, 1.1, TINT if i % 2 else STEEL, 1, i / 16, .08)
        b.add(-.05, .05, 2.8, 5.2, 1.08, 1.15, RINGLIGHT, 1, i / 16, .01)
        for s in np.linspace(3.2, 4.8, 6):
            b.add(-.64, -.46, s - .06, s + .06, .85, .95, STEEL, 1, .5, .02)
            b.add(.46, .64, s - .06, s + .06, .85, .95, STEEL, 1, .5, .02)
        parts.append(on_face(b.mesh(), i * math.tau / 16))
    m = geo.merge(parts)
    m.uvs[:, 1] += 1
    return m


def floor_mesh():
    b = Boxes()
    m = geo.plane(1, 4, 4).transformed(translate(0, FLOOR_Y, -LENGTH / 2) @ scale(13, 1, LENGTH))
    for sx in (-1, 1):
        for q in np.arange(0, LENGTH, 2.0):
            b.add(sx * 3.4 - .16, sx * 3.4 + .16, q + .05, q + 1.95, 0, .22, HULL, .9, .3, .06)
            b.add(sx * 3.4 - .03, sx * 3.4 + .03, q + .2, q + 1.8, .22, .25, STRIP, 1, .9, .005)
    return geo.merge([tag(m, FLOOR), b.mesh().transformed(translate(0, FLOOR_Y, 0))])


class Corridor(Scene):
    name = "corridor"
    label = "Hyperdrive"
    category = "Worlds"
    energy = (0.35, 1.0)
    params = (
        Param("speed", "Speed", 0.5),
        Param("curve", "Curves", 0.5),
        Param("pulse", "Light pulses", 0.65),
        Param("haze", "Haze", 0.5),
        Param("wet", "Wetness", 0.7),
        Param("streaks", "Warp streaks", 0.35),
    )
    palettes = ("Neon Tokyo", "Abyss", "Sunset", "Crimson")
    env = "neon"
    env_intensity = 0.5
    look = dict(bloom=0.15, exposure=1.05, vignette=0.6)

    def setup(self):
        g = self.gfx
        kinds = {
            "a": wall_module(3), "b": wall_module(11, pipes=True), "c": wall_module(23, bays=(0, 4)),
            "d": wall_module(37, bays=(1, 2, 3), pipes=True), "rib": rib_mesh(), "gate": gate_mesh(), "rotor": rotor_mesh(), "floor": floor_mesh(),
        }
        blank = np.zeros((SEGMENTS, 4), "f4")
        self.meshes = {k: g.mesh(m, instances=blank, inst_format="4f", inst_attrs=("in_inst",)) for k, m in kinds.items()}
        self.hull = g.program("scenes/corridor.vert", "scenes/corridor.frag")
        self.streaks = g.program("scenes/corridor_streak.vert", "scenes/corridor_streak.frag")
        self.back = g.fullscreen("scenes/corridor_back.frag")
        self.dist, self.spin, self.last_flow, self.beats = 0.0, 0.0, None, None
        self.surge, self.punch = Spring(0, 60, 13), Spring(0, 120, 13)
        self.shock, self.last_drop = 1e3, 0.0
        self.level = 0.5
        rng = np.random.default_rng(5)
        self.layout = rng.integers(0, 4, WRAP), rng.choice((-1.0, 1.0), WRAP)

    def update(self, a, flow):
        df = 0.0 if self.last_flow is None else min(0.1, max(0.0, flow - self.last_flow))
        self.last_flow = flow
        warp = self.surge.step(smoothstep(0.05, 0.5, a.drop) + 0.35 * a.buildup, a.dt)
        k = self.punch.step(a.kick, a.dt)
        self.warp = max(0.0, warp)
        v = (6 + 44 * self.p.speed) * (0.55 + 0.6 * a.energy + 1.9 * self.warp)
        self.dist = (self.dist + v * df) % (WRAP * LENGTH)
        if a.drop > self.last_drop + 0.3:
            self.shock = 6.0
        self.last_drop = a.drop
        self.shock = min(1e3, self.shock + 190 * a.dt)
        self.spin += df * (0.5 + 1.5 * self.warp)

        # Beat clock for the light pulses: follow the detected beat, but never jump
        now = a.beat_count + a.beat_phase
        if self.beats is None or abs(now - self.beats) > 1:
            self.beats = now
        self.beats += a.dt * a.bpm / 60
        self.beats += (now - self.beats) * min(1, 8 * a.dt)
        self.level = damp(self.level, 0.15 + 0.85 * smoothstep(0.2, 0.7, a.energy), 3, a.dt)

        self.sway = np.array([1.5 * math.sin(flow * 0.31) + 0.5 * math.sin(flow * 0.73), 0.9 * math.sin(flow * 0.23) - 0.7])
        self.cam.pos = np.array([self.sway[0], self.sway[1], 0.0])
        self.cam.target = np.array([self.sway[0] * 0.55 + 1.2 * math.sin(flow * 0.17), self.sway[1] * 0.5 + 0.1, -20.0])
        self.cam.up = (0.22 * math.sin(flow * 0.13) + 0.05 * k * math.sin(flow), 1, 0)
        self.cam.fov = 66 - 8 * a.buildup + 26 * smoothstep(0, 1, self.warp * (a.drop > 0.01)) - 3 * k
        self.cam.near, self.cam.far = 0.1, 330.0

    def _instances(self):
        first = int(self.dist // LENGTH)
        out = {k: [] for k in self.meshes}
        for i in range(-1, SEGMENTS - 1):
            s = (first + i) % WRAP
            row = ((first + i) * LENGTH - self.dist, float(s), self.layout[1][s], 0.0)
            gate = s % 6 == 0
            rotor = s % 12 == 9
            out["gate" if gate else "rib"].append(row)
            out["floor"].append(row)
            out["rotor" if rotor else "abcd"[self.layout[0][s]]].append(row)
        return out

    def render(self, target):
        u = dict(u_dist=self.dist, u_beat=self.beats % 64.0, u_level=self.level, u_warp=self.warp, u_curve=self.p.curve, u_spin=self.spin,
                 u_shock=(self.shock, smoothstep(330, 150, self.shock) if self.shock < 330 else 0.0),
                 u_pulse=self.p.pulse, u_haze=self.p.haze, u_wet=self.p.wet, u_streaks=self.p.streaks, u_wrap=WRAP * LENGTH)
        self.back.run(target, **u)
        self.gfx.state(depth=True)
        self.hull.set(**u)
        for k, rows in self._instances().items():
            if rows:
                self.meshes[k].update_instances(rows)
                self.meshes[k].draw(self.hull)
        self.gfx.state(depth=True, blend="add", depth_write=False)
        self.streaks.set(**u)
        self.gfx.instanced(self.streaks, 4, 420, mode=self.ctx.TRIANGLE_STRIP)
        self.gfx.state(depth=True)
