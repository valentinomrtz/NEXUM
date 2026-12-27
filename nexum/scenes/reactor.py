"""Reactor: a gyroscopic machine of geared, armoured rings around a caged star."""
import math

import numpy as np

from ..core import geometry as geo
from ..core.mathx import Spring, damp, normalize, rotate, scale, smoothstep, translate
from ..core.scene import Param, Scene

# Materials and explode classes, decoded in reactor_common.glsl
DARK, STEEL, TINT, GLOW, CABLE, ARMOUR = range(6)
FIXED, OUT, FAR, FRONT, BACK = range(5)

# radius, half radial thickness, half width, armour segments, teeth
RINGS = ((3.36, 0.27, 0.34, 10, 132), (2.70, 0.22, 0.30, 8, 108), (2.10, 0.18, 0.26, 6, 84))
SHELL_SCALE = 1.36


def tag(m, mat, ao=1.0, cls=FIXED, turn=0.0):
    """Pack material, ambient occlusion, explode class and part angle into the uvs."""
    m.uvs = np.tile(np.array([mat + 0.02 + 0.96 * ao, cls + (turn % 1.0) * 0.999], "f4"), (len(m.positions), 1))
    return m


def around(m, angles, mat, ao=1.0, cls=FIXED, center=0.0):
    """Copies of `m` rotated about Z; every copy explodes along its own radius."""
    return [tag(m.transformed(rotate((0, 0, 1), a)), mat, ao, cls, (a + center) / math.tau) for a in angles]


def arc(r0, r1, z0, z1, a0, a1, ch=0.012, steps=0):
    """Bevelled bar bent around Z: radii r0..r1, height z0..z1, angle a0..a1."""
    prof = np.array([(r0 + ch, z0), (r1 - ch, z0), (r1, z0 + ch), (r1, z1 - ch),
                     (r1 - ch, z1), (r0 + ch, z1), (r0, z1 - ch), (r0, z0 + ch)])
    n = steps or max(2, int((a1 - a0) * 16))
    da = ch / r1
    at = lambda p, a: np.stack([p[:, 0] * math.cos(a), p[:, 0] * math.sin(a), p[:, 1]], -1)  # noqa: E731
    ang = np.linspace(a0 + da, a1 - da, n + 1)
    parts = []
    for p, q in zip(prof, np.roll(prof, -1, 0)):
        d = (q - p) / np.linalg.norm(q - p)
        nr, nz = d[1], -d[0]
        c, s = np.cos(ang), np.sin(ang)
        pos = np.stack([np.stack([v[0] * c, v[0] * s, np.full_like(c, v[1])], -1) for v in (p, q)], 1)
        nor = np.repeat(np.stack([nr * c, nr * s, np.full_like(c, nz)], -1), 2, 0)
        parts.append(geo.Mesh(pos.reshape(-1, 3), nor, np.zeros((2 * n + 2, 2)), geo.grid(n, 1)[:].reshape(-1, 3)[:, ::-1].reshape(-1)))
    mid = np.array([(r0 + r1) / 2, (z0 + z1) / 2])
    small = mid + (prof - mid) * (1 - ch * 2 / np.minimum(r1 - r0, z1 - z0))
    for edge, end, flip in ((ang[0], a0, False), (ang[-1], a1, True)):
        v = np.concatenate([at(prof, edge), at(small, end)])
        i = np.arange(8)
        j = (i + 1) % 8
        tri = np.concatenate([np.stack([i, i + 8, j + 8], 1), np.stack([i, j + 8, j], 1),
                              np.stack([np.full(6, 8), i[1:7] + 9, i[1:7] + 8], 1)])
        tri = tri[:, ::-1] if flip else tri
        parts.append(geo.flat_shaded(geo.Mesh(v, v, np.zeros((16, 2)), tri.reshape(-1).astype("u4"))))
    return geo.merge(parts)


def box(r, z, dr, dt, dz, bevel=0.01, tangent=0.0):
    return geo.rounded_box(dr, dt, dz, min(bevel, min(dr, dt, dz) * 0.4), 1).transformed(translate(r, tangent, z))


def bolt(r, z, size, axis, tangent=0.0):
    """Hex bolt pointing along +-Z (axis=+-1) or outwards (axis=0)."""
    b = geo.flat_shaded(geo.lathe([(size * 1.35, 0), (size * 1.35, size * .3), (size, size * .3), (size, size * .9),
                                   (size * .55, size * .9), (size * .5, size * .5), (0, size * .5)], 6))
    turn = rotate((0, 0, 1), -math.pi / 2) if axis == 0 else rotate((1, 0, 0), axis * math.pi / 2)
    return b.transformed(translate(r, tangent, z) @ turn)


def gear(r0, r1, z, teeth):
    """Closed ring of trapezoid teeth from r0 to r1."""
    w = math.tau * r0 / teeth
    v = np.array([(r0, -.34 * w), (r1, -.17 * w), (r1, .17 * w), (r0, .34 * w)])
    p = np.array([(x, y, s * (z - (.06 * z if x == r1 else 0))) for s in (-1, 1) for x, y in v])
    f = [(0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (4, 5, 6), (4, 6, 7), (0, 2, 1), (0, 3, 2)]
    m = geo.flat_shaded(geo.Mesh(p, p, np.zeros((8, 2)), np.array(f, "u4").reshape(-1)))
    return m


def ring_meshes(R, h, w, seg, teeth, rng):
    """(carrier, race): the gimbal frame, and the toothed wheel spinning inside it."""
    full = np.arange(seg) * math.tau / seg
    pitch = math.tau / seg
    c = []
    lathe = lambda prof, mat, ao: tag(geo.lathe(prof, 160).transformed(rotate((1, 0, 0), math.pi / 2)), mat, ao)  # noqa: E731
    # Channel: inner web and two flanges
    c.append(lathe([(R - h, -w * .9), (R + h * .9, -w * .9), (R + h * .9, -w * .6), (R - h * .35, -w * .6),
                    (R - h * .35, w * .6), (R + h * .9, w * .6), (R + h * .9, w * .9), (R - h, w * .9), (R - h, -w * .9)][::-1],
                   DARK, .75))
    for s, cls in ((1, FRONT), (-1, BACK)):
        z0, z1 = sorted((s * w * .9, s * (w + .035)))
        gap = .11 * pitch
        c += around(arc(R - h * .45, R + h * 1.05, z0, z1, gap / 2, pitch - gap / 2, .014), full, ARMOUR, 1, cls, pitch / 2)
        # Layered second plate, bolts, vents, service boxes
        z2, z3 = sorted((s * (w + .02), s * (w + .065)))
        c += around(arc(R - h * .1, R + h * .8, z2, z3, pitch * .30, pitch * .70, .012), full, TINT, 1, cls, pitch / 2)
        for t in (.12, .26, .74, .88):
            for r in (R - h * .25, R + h * .82):
                c += around(bolt(r, s * (w + .032), .017, s), full + pitch * t, STEEL, 1, cls)
        for i in range(7):
            c += around(box(R + h * .35, s * (w + .066), h * .62, .016, .03, .004), full + pitch * (.40 + i * .033), DARK, .6, cls)
        c += around(box(R + h * .2, s * w * .93, h * 1.1, .07 * R * pitch, .1, .012), full, STEEL, .8, FIXED)
        c += around(bolt(R + h * .2, s * (w + .02), .03, s), full, STEEL, 1, FIXED)
        # Light channel along the inner edge, plus its lip
        c += around(arc(R - h * .86, R - h * .66, *sorted((s * w * .8, s * w * .97)), .015, pitch - .015, .006), full, GLOW, 1, FIXED)
        c += [tag(arc(R - h * 1.06, R - h * .92, *sorted((s * w * .7, s * w * 1.02)), 0, math.tau, .008, 160), STEEL, 1)]
        # Small random boxes in the gaps between flange and plates
        for _ in range(seg * 5):
            a = rng.uniform(0, math.tau)
            c += around(box(R + h * .93, s * w * rng.uniform(.66, .84), h * rng.uniform(.1, .3), rng.uniform(.04, .16), w * .16, .006), [a], (DARK, STEEL, TINT)[rng.integers(3)], .8)
    # Inner face: pads that catch the core light, and a cable loom
    for i in range(seg * 4):
        a = i * math.tau / (seg * 4)
        c += around(box(R - h * 1.05, 0, h * .2, R * pitch * .19, w * (1.1 if i % 2 else .7), .012), [a], ARMOUR if i % 4 == 1 else DARK, .9)
    k = seg * 3
    for ph, z in ((0, .62), (2.1, -.62)):
        loom = lambda t: np.stack([(R - h * 1.12) * np.cos(t * math.tau), (R - h * 1.12) * np.sin(t * math.tau),  # noqa: E731
                                   w * (z + .12 * np.sin(t * math.tau * k + ph))], -1)
        c.append(tag(geo.tube(loom, .016, 260, 6), CABLE, .9))
    for s in (1, -1):   # gimbal bearings, on the local X axis
        axle = geo.lathe([(0, .30), (.05, .30), (.05, .20), (.10, .20), (.10, .15), (.135, .15), (.135, .05), (.17, .05), (.17, -.1)][::-1], 28)
        c.append(tag(axle.transformed(translate(s * (R + h * .8), 0, 0) @ rotate((0, 0, 1), -s * math.pi / 2)), STEEL, .95))
        c += around(box(R + h * .95, 0, h * .5, .42, w * 1.5, .03), [0 if s > 0 else math.pi], TINT, 1)
        c += [m for t in (-.17, .17) for z in (-.5, .5) for m in around(bolt(R + h * 1.2, z * w, .022, 0, t), [0 if s > 0 else math.pi], STEEL, 1)]

    g = [lathe([(R - h * .25, -w * .5), (R + h * .62, -w * .5), (R + h * .62, w * .5), (R - h * .25, w * .5)][::-1], STEEL, .7)]
    g += around(gear(R + h * .6, R + h * 1.02, w * .46, teeth), np.arange(teeth) * math.tau / teeth, STEEL, .95)
    n = seg * 2
    g += around(arc(R + h * .98, R + h * 1.1, -w * .17, w * .17, .06, math.tau / n - .06, .008), np.arange(n) * math.tau / n, GLOW, 1)
    g += around(box(R + h * 1.02, 0, h * .3, .1, w * .8, .01), np.arange(n) * math.tau / n, TINT, 1)
    return geo.merge(c), geo.merge(g)


def patch(lon, lat, r0, r1, ch, n=6):
    """Bevelled spherical plate covering lon x lat (centre at lon 0)."""
    def at(u, v, r):
        a, b = lon * u, lat[0] + (lat[1] - lat[0]) * (v * .5 + .5)
        return np.stack([r * np.cos(b) * np.sin(a), r * np.sin(b), r * np.cos(b) * np.cos(a)], -1)
    k = np.linspace(-1, 1, n + 1)
    inset = 1 - ch * 3
    u, v = np.meshgrid(k * inset, k * inset, indexing="ij")
    top = at(u, v, r1).reshape(-1, 3)
    m = [geo.Mesh(top, top / r1, np.zeros((len(top), 2)), geo.grid(n, n))]
    e = np.concatenate([np.stack([k, 0 * k - 1], 1), np.stack([0 * k + 1, k], 1), np.stack([-k, 0 * k + 1], 1), np.stack([0 * k - 1, -k], 1)])
    loops = [at(e[:, 0] * inset, e[:, 1] * inset, r1), at(e[:, 0], e[:, 1], r1 - ch * .25), at(e[:, 0], e[:, 1], r0)]
    for p, q in zip(loops, loops[1:]):
        pos = np.stack([p, q], 1).reshape(-1, 3)
        m.append(geo.flat_shaded(geo.Mesh(pos, pos, np.zeros((len(pos), 2)), geo.grid(len(e) - 1, 1))))
    out = geo.merge(m)
    f = out.indices.reshape(-1, 3)
    fn = np.cross(out.positions[f[:, 1]] - out.positions[f[:, 0]], out.positions[f[:, 2]] - out.positions[f[:, 0]])
    if (fn * out.normals[f[:, 0]]).sum() < 0:
        out.indices = f[:, ::-1].reshape(-1)
    return out


SHELL_BANDS = ((12, .17, .50), (10, .62, .96))   # plates per band, latitude range; mirrored south


def shell_mesh():
    parts = []
    for n, a, b in SHELL_BANDS:
        half = math.pi / n
        for lat in ((a, b), (-b, -a)):
            mid = (lat[0] + lat[1]) / 2
            span = b - a
            for i in range(n):
                spin = rotate((0, 1, 0), (i + .5) * math.tau / n)
                put = lambda m, mat, ao=1.0: parts.append(tag(m.transformed(spin), mat, ao))  # noqa: E731
                put(patch(half * .80, lat, .95, 1.0, .02), DARK, .9)
                put(patch(half * .66, (mid - span * .36, mid + span * .36), .99, 1.045, .025), ARMOUR)
                put(patch(half * .30, (mid - span * .2, mid + span * .2), 1.04, 1.065, .03, 3), TINT if i % 2 else DARK)
                put(patch(half * .05, (mid - span * .16, mid + span * .16), 1.06, 1.075, .01, 2), GLOW)
                for u in (-.72, .72):
                    for v in (-.42, .42):
                        d = rotate((0, 1, 0), half * u) @ rotate((1, 0, 0), -(mid + span * v))
                        put(bolt(0, 0, .014, 1).transformed(d @ translate(0, 0, .998)), STEEL)
    for s in (1, -1):   # polar injectors
        inj = geo.lathe([(.50, .84), (.46, .93), (.36, .96), (.36, 1.02), (.30, 1.02), (.30, .98), (.22, .98), (.22, 1.10), (.17, 1.10),
                         (.17, 1.16), (.12, 1.16), (.10, 1.22), (0, 1.22)], 48)
        parts.append(tag(inj.transformed(rotate((1, 0, 0), 0 if s > 0 else math.pi)), STEEL, .9))
        for i in range(12):
            fin = geo.rounded_box(.03, .16, .14, .008, 1).transformed(rotate((0, 1, 0), i * math.tau / 12) @ translate(0, s * 1.0, .29))
            parts.append(tag(fin, TINT, 1))
    return geo.merge(parts)


class Reactor(Scene):
    name = "reactor"
    label = "Reactor"
    category = "Models"
    energy = (0.3, 1.0)
    params = (
        Param("spin", "Gyro motion", 0.55),
        Param("open", "Open shell", 0.0),
        Param("core", "Core power", 0.6),
        Param("lights", "Light strips", 0.6),
        Param("rays", "Light rays", 0.55),
        Param("zoom", "Zoom", 0.5),
    )
    palettes = ("Ember", "Abyss", "Ultraviolet", "Neon Tokyo")
    env = "studio"
    look = dict(bloom=0.14, exposure=1.0)

    def setup(self):
        g, rng = self.gfx, np.random.default_rng(7)
        self.rings = [tuple(g.mesh(m) for m in ring_meshes(*r, rng)) for r in RINGS]
        self.shell = g.mesh(shell_mesh())
        self.ball = g.mesh(geo.icosphere(5))
        self.metal = g.program("scenes/reactor.vert", "scenes/reactor.frag")
        self.black = g.program("scenes/reactor.vert", "scenes/reactor_black.frag", defines={"OWN_VP": 1})
        self.plasma = g.program("scenes/reactor_core.vert", "scenes/reactor_core.frag")
        self.arcs = g.program("scenes/reactor_arcs.vert", "scenes/reactor_arcs.frag")
        self.dust = g.program("scenes/reactor_dust.vert", "scenes/reactor_dust.frag")
        self.back = g.fullscreen("scenes/reactor_back.frag")
        self.rays = g.fullscreen("scenes/reactor_rays.frag")
        self.add = g.program("common/fullscreen.vert", "post/copy.frag")
        self.shadow = g.shadow_map(2048)
        self.resize(self.size)
        self.phase, self.phase_goal, self.last_flow = 0.6, 0.6, None
        self.turn, self.shell_turn = 0.0, 0.0
        self.gimbal = Spring(0.6, 90, 13)
        self.opening, self.punch, self.dolly = Spring(0, 38, 7.5), Spring(0, 130, 12), Spring(0, 30, 9)
        self.model, self.spins = np.eye(4), []

    def resize(self, size):
        if hasattr(self, "mask"):
            self.mask.release(), self.shafts.release()
        low = size[0] // 3, size[1] // 3
        self.mask, self.shafts = self.gfx.target(low, depth=True), self.gfx.target(low)

    def update(self, a, flow):
        df = 0.0 if self.last_flow is None else min(0.1, max(0.0, flow - self.last_flow))
        self.last_flow = flow
        rate = 0.3 + 1.4 * self.p.spin
        # Gimbals index like a watch: every beat turns the rings, each bar they click into one plane.
        drive = smoothstep(0.25, 0.5, a.energy)
        self.phase_goal += df * rate * (0.55 - 0.45 * drive)
        if a.beat and drive > 0.1:
            if a.beat_count % 4 == 0:
                self.phase_goal = math.ceil(self.phase_goal / math.pi - 0.05) * math.pi
            else:
                self.phase_goal += drive * rate * 0.42
        phase = self.gimbal.step(self.phase_goal, a.dt)
        self.turn += df * rate * (0.8 + 1.2 * a.energy + 2.5 * a.buildup)
        self.shell_turn += df * (0.25 + 0.5 * a.energy)

        want = max(self.p.open, smoothstep(0.12, 0.55, a.drop))
        e = self.opening.step(want - 0.05 * a.buildup, a.dt)
        k = self.punch.step(a.kick, a.dt)
        self.explode, self.kick = e, k

        base = rotate((1, 0, 0), 0.30 * math.sin(flow * 0.21) + 0.1) @ rotate((0, 1, 0), 0.32 * math.sin(flow * 0.17))
        self.frames, m = [], base
        for i in range(len(RINGS)):
            tilt = phase * (0.0, 1.0, -2.0)[i]
            axis = (0, 1, 0) if i % 2 else (1, 0, 0)
            # Bearings sit on local X, so every other ring is mounted a quarter turn round.
            m = m @ rotate(axis, tilt)
            carrier = m @ rotate((0, 0, 1), math.pi / 2 * (i % 2))
            race = m @ rotate((0, 0, 1), self.turn * (0.5, -0.8, 1.1)[i])
            self.frames.append((carrier, race))
        self.core_frame = base @ rotate((0, 0, 1), 0.35) @ rotate((1, 0, 0), 0.25) @ rotate((0, 1, 0), self.shell_turn) @ scale(SHELL_SCALE)

        d = self.dolly.step(e, a.dt)
        yaw = 0.55 * math.sin(flow * 0.13) + 0.25
        dist = (10.9 - 4.2 * self.p.zoom) * (1 + 0.16 * d) - 0.25 * k - 0.7 * a.buildup
        self.cam.fov = 44 - 1.5 * k + 5 * smoothstep(0.5, 1, a.drop)
        self.cam.orbit(yaw, 0.22 + 0.14 * math.sin(flow * 0.19), dist, (0.12 * math.sin(flow * 0.23), 0, 0))
        self.cam.up = (0.10 * math.sin(flow * 0.15), 1, 0)

    def _draw(self, sh):
        e = self.explode
        for i, ((carrier, race), (R, h, w, seg, _), (cm, rm)) in enumerate(zip(self.frames, RINGS, self.rings)):
            grow = 1 + e * (0.13 + 0.05 * i)
            for mesh, frame, kind in ((cm, carrier, 0), (rm, race, 1)):
                sh.set(u_model=frame @ scale(grow), u_part=kind, u_ring=(R, h, w, float(i)))
                mesh.draw(sh)
        sh.set(u_model=self.core_frame, u_part=2, u_ring=(1.0, .1, .1, 3.0))
        self.shell.draw(sh)

    def render(self, target):
        g = self.gfx
        light = normalize((-0.55, 0.9, 0.75))
        common = dict(u_open=self.explode, u_kick=self.kick, u_core=self.p.core, u_lights=self.p.lights,
                      u_light=tuple(light), u_core_inv=np.linalg.inv(self.core_frame))
        depth_vp = self.shadow.begin(light, radius=5.2)
        g.state(depth=True)
        self.black.set(u_vp=depth_vp, **common)
        self._draw(self.black)

        # Core seen through the moving machinery: the source for the light shafts
        self.mask.use()
        self.mask.clear()
        vp = self.cam.proj(self.size[0] / self.size[1]) @ self.cam.view()
        self.black.set(u_vp=vp)
        self._draw(self.black)
        self.plasma.set(u_model=self.core_frame, **common)
        self.ball.draw(self.plasma)

        c = vp @ np.array([0, 0, 0, 1.0])
        self.rays.set(u_center=(c[0] / c[3] * .5 + .5, c[1] / c[3] * .5 + .5), u_rays=self.p.rays)
        self.rays.tex(u_mask=self.mask).run(self.shafts, **common)

        self.back.run(target, **common)
        g.state(depth=True, cull=False)
        self.metal.set(u_shadow_mat=depth_vp, **common).tex(u_shadow=self.shadow.tex)
        self._draw(self.metal)
        self.plasma.set(u_model=self.core_frame, **common)
        self.ball.draw(self.plasma)

        g.state(depth=True, blend="add", depth_write=False)
        self.arcs.set(**common)
        g.instanced(self.arcs, 128, 9, mode=self.ctx.TRIANGLE_STRIP)
        self.dust.set(**common)
        g.points(self.dust, 700)
        g.state(depth=False, blend="add", depth_write=False)
        g.points(self.add.tex(u_src=self.shafts), 3, mode=self.ctx.TRIANGLES)
        g.state(depth=True)
