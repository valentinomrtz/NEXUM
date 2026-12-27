"""Foundry: a machine hall whose presses, gears and sparks are driven by the kick."""
import math

import moderngl
import numpy as np

from ..core.geometry import Mesh, compute_normals, flat_shaded, lathe, merge, rounded_box, tube
from ..core.mathx import Spring, damp, look_at, normalize, ortho, rotate, smoothstep, translate
from ..core.scene import Param, Scene
from .bunker import Haze, smoke_volume
from .lasers import bars

STEEL, BARE, HAZARD, HOT, PAINT = range(5)          # surface kinds, stored in uv.x (see foundry.frag)
PRESSES = np.array([(0, -12.5, 1.9)] + [(s * 7.9, 1.0 - 7.2 * k, 1.15) for k in range(4) for s in (-1, 1)])
ANVIL, STROKE = 1.62, 1.75
SLOTS, SPARKS, GRIND = 6, 1500, 1600
GEAR_Z = -9.6


def tag(mesh, kind):
    uv = mesh.uvs.copy()
    uv[:, 0] = np.clip(uv[:, 0], 0, 1) + 2 * kind
    return Mesh(mesh.positions, mesh.normals, uv, mesh.indices)


def box(x, y, z, sx, sy, sz, kind=STEEL, bevel=0.05):
    return tag(rounded_box(sx, sy, sz, bevel, 1).transformed(translate(x, y, z)), kind)


def rod(x, y0, y1, z, r, kind=BARE, nu=28):
    return tag(lathe([(0, 0), (r, 0), (r, y1 - y0), (0, y1 - y0)], nu).transformed(translate(x, y0, z)), kind)


def bolts(points, r=0.075, h=0.07, axis=(1, 0, 0), angle=0.0):
    m = lathe([(r, 0), (r, h), (0, h)], 6).transformed(rotate(axis, angle))
    return [tag(m.transformed(translate(*p)), BARE) for p in points]


def press_body():
    parts = [box(0, 0.3, 0, 4.4, 0.6, 3.4, PAINT), box(0, 0.95, 0, 3.7, 0.7, 2.8, STEEL),
             box(0, 1.42, 0, 2.3, 0.36, 1.9, BARE, 0.03),
             box(0, 6.3, 0, 4.3, 1.3, 3.0, PAINT), box(0, 7.05, 0, 3.4, 0.3, 2.4, STEEL)]
    for x in (-1.6, 1.6):
        for z in (-1.0, 1.0):
            parts += [rod(x, 1.2, 5.8, z, 0.2)]
            parts += [tag(lathe([(.36, 0), (.36, .22), (.29, .26), (.29, .42), (0, .42)], 18).transformed(translate(x, 1.25, z)), STEEL)]
        parts += [box(x * 0.62, 6.3, 1.56, 0.16, 1.3, 0.2), box(x * 1.36, 6.3, 0.0, 0.2, 1.1, 1.4)]
    parts.append(box(0, 6.72, 1.52, 3.9, 0.2, 0.08, HAZARD, 0.01))
    parts.append(box(0, 0.42, 1.72, 4.0, 0.18, 0.06, HAZARD, 0.01))
    parts.append(tag(lathe([(.95, 0), (.95, .18), (.8, .24), (.8, 1.5), (.9, 1.56), (.9, 1.8), (.5, 1.95), (0, 1.95)], 28)
                     .transformed(translate(0, 7.2, 0)), STEEL))
    for s in (-1, 1):                                    # hydraulic lines looping into the crown
        c = lambda t, s=s: np.stack([s * (0.75 + 0.95 * np.sin(t * np.pi * .75)), 8.7 - 2.0 * np.abs(t) ** 1.5, 0.45 + 0.5 * np.sin(t * np.pi)], -1)
        parts.append(tag(tube(c, 0.09, 24, 8, closed=False), BARE))
        parts += bolts([(s * 1.95, 6.0 + .3 * k, 1.5) for k in range(3)], angle=math.pi / 2)
        parts += bolts([(s * (.6 + .4 * k), .95, 1.4) for k in range(3)], angle=math.pi / 2)
    parts += bolts([(1.0 * math.cos(a) * .88, 7.38, 1.0 * math.sin(a) * .88) for a in np.arange(10) * math.tau / 10])
    return merge(parts)


def press_ram():
    """The moving head, modelled at the bottom of its stroke."""
    y = ANVIL + 0.18
    parts = [box(0, y + .16, 0, 2.0, 0.32, 1.6, BARE, 0.03), box(0, y + .55, 0, 2.7, 0.5, 2.1, STEEL),
             box(0, y + 1.1, 0, 3.9, 0.7, 2.6, PAINT, 0.07), box(0, y + 1.1, 1.33, 3.5, 0.3, 0.05, HAZARD, 0.01),
             box(0, y + 1.55, 0, 2.2, 0.3, 1.8, STEEL), rod(0, y + 1.6, y + 4.9, 0, 0.55, nu=36)]
    for x in (-1.6, 1.6):
        for z in (-1.0, 1.0):
            parts.append(tag(lathe([(.3, 0), (.36, .04), (.36, 1.1), (.3, 1.14), (.2, 1.14)], 18).transformed(translate(x, y + .55, z)), BARE))
        parts.append(rod(x * .55, y + 1.3, y + 4.6, -.7, 0.13, nu=14))
    parts += bolts([(-1.5 + .5 * k, y + .86, 1.32) for k in range(7)], .06, .06, angle=math.pi / 2)
    return merge(parts)


def gear(teeth=28, depth=0.9, spokes=6):
    """Spur gear of pitch radius 1 in the XY plane."""
    m = np.tile([-.29, -.17, .17, .29], teeth) + np.repeat(np.arange(teeth), 4)
    r = np.tile([.0, 1.0, 1.0, .0], teeth) * (4.2 / teeth) + 1 - 2.2 / teeth
    a = np.append(m, m[0] + teeth) * math.tau / teeth
    r = np.append(r, r[0])
    outer = np.stack([r * np.cos(a), r * np.sin(a)], -1)
    n = len(a)

    def plate(r0, ring, z, flip):
        inner = np.stack([r0 * np.cos(a), r0 * np.sin(a)], -1)
        p = np.concatenate([np.c_[inner, np.full(n, z)], np.c_[ring, np.full(n, z)]])
        i = np.arange(n - 1)
        f = np.stack([i, n + i, n + i + 1, i, n + i + 1, i + 1], -1).reshape(-1, 3)
        return p, (f[:, ::-1] if flip else f).reshape(-1)

    def wall(ring, h, flip):
        p = np.concatenate([np.c_[ring, np.full(n, -h)], np.c_[ring, np.full(n, h)]])
        i = np.arange(n - 1)
        f = np.stack([i, i + 1, n + i + 1, i, n + i + 1, n + i], -1).reshape(-1, 3)
        return p, (f[:, ::-1] if flip else f).reshape(-1)

    def solid(pi):
        p, i = pi
        return flat_shaded(Mesh(p.astype("f4"), p.astype("f4"), np.zeros((len(p), 2), "f4"), i.astype("u4")))
    h = depth / 10
    circle = lambda q: np.stack([q * np.cos(a), q * np.sin(a)], -1)
    parts = [plate(.74, outer, h, False), plate(.74, outer, -h, True), wall(outer, h, False), wall(circle(.74), h, True),
             plate(.09, circle(.24), h * 1.5, False), plate(.09, circle(.24), -h * 1.5, True), wall(circle(.24), h * 1.5, False)]
    parts = [tag(solid(p), STEEL) for p in parts]
    for k in range(spokes):
        parts.append(box(.49, 0, 0, .54, .13, h * 1.2, STEEL, .012).transformed(rotate((0, 0, 1), k * math.tau / spokes)))
    ring = np.arange(12) * math.tau / 12
    parts += [m.transformed(rotate((1, 0, 0), 0)) for m in
              bolts([(.81 * math.cos(t), .81 * math.sin(t), h) for t in ring], .022, .025, angle=math.pi / 2)]
    return merge(parts)


def hall():
    """Everything that never moves: columns, roof trusses, crane rails, pipes, window walls."""
    parts = []
    for z in np.arange(4.6, -30, -7.2):
        for s in (-1, 1):
            x = s * 12.2
            parts += [box(x, 8, z, .2, 16, 1.0, STEEL, .02), box(x - .45, 8, z, .12, 16, 1.0, STEEL, .02), box(x + .45, 8, z, .12, 16, 1.0, STEEL, .02)]
        t = np.linspace(-12.2, 12.2, 15)
        lo, hi = np.stack([t, 0 * t + 14.2, 0 * t + z], -1), np.stack([t, 16.4 - np.abs(t) * .08, 0 * t + z], -1)
        for d in (-.3, .3):
            o = [0, 0, d]
            parts += [tag(bars(q[:-1] + o, q[1:] + o, .13), STEEL) for q in (lo, hi)]
        parts += [tag(bars(lo, hi, .07), STEEL), tag(bars(lo[:-1], hi[1:], .06), STEEL)]
    for s in (-1, 1):
        parts.append(box(s * 11.4, 11.6, -11, .6, .8, 42, PAINT, .04))              # crane rails
        parts.append(box(s * 1.9, .05, -11, .16, .14, 42, BARE, .02))               # ingot track in the floor
        for k, (y, r) in enumerate(((3.6, .34), (4.7, .2), (10.2, .42))):           # wall pipes with flanges
            pipe = lathe([(r, 0), (r, 42)], 16).transformed(translate(s * 12.6, y, -33) @ rotate((1, 0, 0), math.pi / 2))
            parts.append(tag(pipe, BARE if k == 1 else PAINT))
            fl = lathe([(r, 0), (r + .12, 0), (r + .12, .16), (r, .16)], 16)
            parts += [tag(fl.transformed(translate(s * 12.6, y, z) @ rotate((1, 0, 0), math.pi / 2)), BARE) for z in np.arange(-28, 9, 3.6)]
        # wall: solid panels with tall window slots between them, so the key light breaks into shafts
        for z in np.arange(1.0, -30, -7.2):
            parts.append(box(s * 13.6, 8, z, .3, 16, 4.4, STEEL, .03))
            parts.append(box(s * 13.6, 2.6, z + 3.6, .3, 5.2, 2.8, STEEL, .03))
            parts += [box(s * 13.6, yy, z + 3.6, .12, .12, 2.8, STEEL, .02) for yy in (7.5, 9.8, 12.1, 14.4)]
    for x in np.arange(-12, 13, 4.0):                                                # roof sheets with skylight gaps
        parts.append(box(x, 17.2, -11, 2.7, .1, 44, STEEL, .02))
    return merge(parts)


def chain_link():
    a = lambda t: t * math.tau
    c = lambda t: np.stack([.11 * np.cos(a(t)), .11 * np.sin(a(t)) + .085 * np.tanh(4 * np.sin(a(t))), 0 * t], -1)
    return tag(tube(c, .036, 20, 7), BARE)


class Foundry(Scene):
    name = "foundry"
    label = "Foundry"
    category = "Worlds"
    energy = (0.4, 1.0)
    params = (
        Param("sparks", "Sparks", 0.6),
        Param("heat", "Molten heat", 0.6),
        Param("smoke", "Smoke", 0.5),
        Param("force", "Impact", 0.6),
        Param("beacons", "Warning beams", 0.55),
    )
    palettes = ("Ember", "Crimson", "Ice", "Acid")
    env = "studio"
    env_intensity = 0.3
    look = dict(bloom=0.15, exposure=1.1, vignette=0.5, grain=0.045)

    def setup(self):
        g = self.gfx
        self.smoke = smoke_volume(g)
        self.solid = g.program("scenes/foundry.vert", "scenes/foundry.frag")
        self.caster = g.program("scenes/foundry.vert", "scenes/bunker_depth.frag", defines={"DEPTH": 1})
        self.spark = g.program("scenes/foundry_spark.vert", "scenes/foundry_spark.frag")
        self.back = g.program("scenes/foundry_furnace.vert", "scenes/foundry_furnace.frag")
        self.floor = g.program("scenes/foundry_furnace.vert", "scenes/foundry_floor.frag", defines={"FLOOR": 1})
        self.shadow = g.shadow_map(2048)
        self.haze = Haze(g, "scenes/foundry_haze.frag", self.size)

        fmt = dict(inst_format="4f 4f", inst_attrs=("in_a", "in_b"))     # xyz scale | yaw, roll, id, -
        n = len(PRESSES)
        yaw = [0] + [(-s) * math.pi / 2 * 0.72 for _ in range(4) for s in (-1, 1)]
        inst = np.array([(x, 0, z, s, yaw[i], 0, i, 0) for i, (x, z, s) in enumerate(PRESSES)], "f4")
        inst = inst[np.argsort(-inst[:, 2])]
        self.body = g.mesh(press_body(), instances=inst, **fmt)
        self.ram = g.mesh(press_ram(), instances=inst, **fmt)
        self.ingot = g.mesh(box(0, ANVIL + .09, 0, 1.5, .18, 1.1, HOT, .04), instances=inst, **fmt)
        self.gears = g.mesh(gear(), instances=np.zeros((5, 8)), **fmt)
        self.hall = g.mesh(hall(), instances=[(0, 0, 0, 1, 0, 0, -1, 0)], **fmt)
        links = [(x, 14.0 - .30 * k, z, 1.6, (k % 2) * math.pi / 2 + x, 0, -1, k)
                 for x, z, m in ((-3.6, 0.0, 26), (4.2, -2.2, 22), (-5.0, -8.0, 30), (5.2, -9.5, 26)) for k in range(m)]
        self.chain = g.mesh(chain_link(), instances=np.array(links, "f4"), **fmt)

        self.events = np.zeros((SLOTS, 4), "f4")      # age, seed, strength, everything-hits flag
        self.events[:, 0] = 99
        self.slot, self.last_kick, self.since = 0, 0.0, 9.0
        self.presence, self.all_hit = 0.0, 0.0
        self.last_drop = 0.0
        self.hot = np.zeros(n)
        self.shove = Spring(0, 70, 8)
        self.gear_turn = 0.0

    def resize(self, size):
        self.haze.resize(size)

    # -- machinery -------------------------------------------------------------
    def _strokes(self, a):
        """Ram heights 0 (contact) .. 1 (raised). They fall just BEFORE the beat, so contact is on the kick."""
        i = np.arange(len(PRESSES))
        side = (i + 1) // 2 + (i % 2)
        def hits(beat):
            w = np.where((side + beat) % 2 == 0, 1.0, self.all_hit)
            w[0] = 1.0
            return w
        ph = a.beat_phase
        up = smoothstep(0.07, 0.72, ph)
        rise = 1 - up * up * (3 - 2 * up)
        fall = max(0.0, (ph - 0.84) / 0.16) ** 2.6
        bounce = 0.05 * math.sin(min(1.0, ph / 0.07) * math.pi)
        down = np.maximum(hits(a.beat_count) * (rise - bounce), hits(a.beat_count + 1) * fall)
        idle = 0.10 * np.sin(a.time * 0.7 + i * 1.3) * (1 - self.presence)
        tremble = 0.02 * a.buildup * math.sin(a.time * 61)
        return 1 - down * self.presence + idle * 0.5 + 0.12 * a.buildup + tremble, hits(a.beat_count)

    def _impact(self, a):
        struck = a.kick > 0.45 and a.kick > self.last_kick + 0.2 and self.since > 0.17
        self.last_kick = a.kick
        self.since += a.dt
        self.events[:, 0] += a.dt
        big = a.drop > 0.8 and self.last_drop <= 0.8
        self.last_drop = a.drop
        if struck or big:
            self.since = 0.0
            self.slot = (self.slot + 1) % SLOTS
            self.events[self.slot] = (0, (a.beat_count * 7.31 + 1) % 997, 2.1 if big else 0.75 + 0.35 * a.energy, 1.0 if big else self.all_hit)
        return struck or big

    def update(self, a, flow):
        self.presence = max(damp(self.presence, 0, 1.5, a.dt), min(1.0, a.kick * 1.05))
        self.all_hit = damp(self.all_hit, smoothstep(0.7, 0.9, a.energy) if a.drop < 0.5 else 1.0, 3, a.dt)
        struck = self._impact(a)
        height, hit = self._strokes(a)
        self.hot *= math.exp(-a.dt * 5)
        if struck:
            self.hot = np.maximum(self.hot, hit * self.presence)
        scale_ = PRESSES[:, 2]
        base = 0.22 + 0.5 * a.buildup + 0.2 * a.bass
        heat = (base + 1.8 * self.hot + 0.8 * a.drop) * (0.3 + 1.2 * self.p.heat)
        lights = np.stack([PRESSES[:, 0], (ANVIL + 0.15) * scale_, PRESSES[:, 1], heat * scale_ ** 2], 1).astype("f4")

        # Gears ratchet: one eased notch per beat, a slow creep in between, faster through the build-up.
        self.gear_turn += a.dt * (0.05 + 0.5 * a.buildup)
        notch = a.beat_count + (1 - (1 - min(1, a.beat_phase * 2.6)) ** 3) * 1.0
        turn = self.gear_turn + notch * (math.tau / 28)
        gears = []
        for x, y, z, r, d, off in ((-7.3, 10.7, GEAR_Z, 4.2, 1, 0), (7.3, 10.7, GEAR_Z, 4.2, -1, .11), (-11.8, 14.9, GEAR_Z, 2.1, -2, .1),
                                   (11.8, 14.9, GEAR_Z, 2.1, 2, 0), (0, 9.0, GEAR_Z - 10, 7.5, .5, 0)):
            gears.append((x, y, z, r, 0, (turn * d + off) % math.tau, -1, 0))
        self.gears.update_instances(np.array(gears, "f4"))

        s = self.since
        k = self.shove.step(1.0 if s < 0.06 else 0.0, a.dt)
        force = self.p.force * 1.6
        slam = math.exp(-s * 8) * min(1.3, self.presence) * force * (1 + 1.5 * a.drop)
        shake = 0.035 * slam * np.array([math.sin(s * 47 + 1), math.sin(s * 61), 0])
        self.u = dict(
            u_ram=(height * STROKE).astype("f4"), u_lights=lights, u_hit=self.events, u_since=min(s, 9.0),
            u_amt=(self.p.sparks, self.p.heat, self.p.smoke, self.p.beacons),
            u_sway=(flow, math.exp(-s * 2.5) * force * self.presence, a.drop, a.buildup),
            u_key=(0.55 + 0.45 * a.energy) * (1 - 0.35 * a.buildup), u_light_dir=tuple(normalize((0.62, 0.62, -0.48))))

        c = self.cam
        c.fov = 57 - 5.0 * k * force * 0.6 + 4 * a.buildup
        c.near, c.far = 0.1, 90.0
        drift = np.array([2.2 * math.sin(flow * 0.10), 2.3 + 0.7 * math.sin(flow * 0.073), 8.6 - 1.4 * math.sin(flow * 0.05) - 2.0 * a.buildup])
        c.pos = drift + shake
        c.target = np.array([0.5 * math.sin(flow * 0.077), 6.3, -13]) + shake * 3
        c.up = (0.03 * math.sin(flow * 0.09) + 0.012 * slam * math.sin(s * 40), 1, 0)

    def _machines(self, sh, hall=True):
        # near and big first, so the expensive surface shader is mostly rejected by depth
        for kind, mesh in ((0, self.body), (1, self.ram), (2, self.ingot), (4, self.chain), (3, self.gears)) + ((0, self.hall),) * hall:
            sh.set(u_kind=float(kind))
            mesh.draw(sh)

    def render(self, target):
        g, sm = self.gfx, self.shadow
        g.state(depth=True)
        sm.begin(self.u["u_light_dir"], center=(0, 7, -10), radius=25)
        self.caster.set(u_vp=sm.matrix, **self.u)
        self._machines(self.caster)
        target.use()
        u = dict(self.u, u_shadow_mat=sm.matrix)
        for sh in (self.back, self.solid, self.spark, self.floor):
            sh.set(**u)
            sh.tex(u_smoke=self.smoke, u_shadow=sm.tex)
        for flip in (-1.0, 1.0):               # reflections first, then the oily floor over them
            for sh in (self.back, self.solid, self.spark):
                sh.set(u_flip=flip)
            g.state(depth=True)
            self._machines(self.solid, hall=flip > 0)
            g.points(self.back, 6, mode=moderngl.TRIANGLES)
            g.state(depth=True, blend="add", depth_write=False)
            g.instanced(self.spark, 6, SLOTS * SPARKS + GRIND)
            if flip < 0:
                g.state(depth=True, blend="premul")
                g.points(self.floor, 6, mode=moderngl.TRIANGLES)
        g.state(depth=True)
        self.haze.draw(target, dict(u_smoke=self.smoke, u_shadow=sm.tex), **u)
