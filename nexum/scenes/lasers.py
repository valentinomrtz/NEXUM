"""Laser Cathedral: a gothic arena of trusses where hundreds of beams scan the haze."""
import math

import moderngl
import numpy as np

from ..core.geometry import Mesh, flat_shaded, lathe, merge
from ..core.mathx import Spring, damp, rotate, scale, smoothstep, translate
from ..core.scene import Param, Scene
from .bunker import smoke_volume

BEAMS, HEADS, SHEETS = 288, 28, 6
ARCHES = 9
CRYSTAL = np.array([0.0, 7.3, -11.5])
ORDER = (0, 1, 4, 3, 2)          # fans, tunnel, vault, crystal, lattice


def bars(p0, p1, radius, uv0=0.0, uv1=1.0):
    """Square bars between point arrays p0 and p1 (N,3), flat shaded. uv = (uv0..uv1, bar index)."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    n = len(p0)
    d = p1 - p0
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    ref = np.where(np.abs(d[:, 1:2]) > 0.9, [[1.0, 0, 0]], [[0.0, 1, 0]])
    x = np.cross(d, ref)
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    y = np.cross(d, x)
    r = np.broadcast_to(np.asarray(radius, float).reshape(-1, 1), (n, 1))
    c = [(x + y) * r, (y - x) * r, (-x - y) * r, (x - y) * r]
    u0, u1 = (np.broadcast_to(np.asarray(u, float), (n,)) for u in (uv0, uv1))
    pos, nor, uv = [], [], []
    for k, nn in enumerate((y, -x, -y, x)):
        a, b = c[k], c[(k + 1) % 4]
        for q, u in ((p0 + a, u0), (p0 + b, u0), (p1 + b, u1), (p0 + a, u0), (p1 + b, u1), (p1 + a, u1)):
            pos.append(q)
            nor.append(nn)
            uv.append(np.stack([u, np.arange(n)], -1))
    pos, nor, uv = (np.stack(v, 1).reshape(-1, v[0].shape[-1]).astype("f4") for v in (pos, nor, uv))
    return Mesh(pos, nor, uv, np.arange(len(pos), dtype="u4"))


def ogive(t, w=11.5, spring=3.0, c=2.5):
    """Pointed arch, t 0..1 from the left foot over the apex to the right foot."""
    s = np.abs(np.asarray(t) * 2 - 1)                       # 1 at the feet, 0 at the apex
    r = w + c
    top = math.acos(c / r)
    arc = r * top
    foot = spring / (spring + arc)
    a = np.clip((1 - foot - s) / (1 - foot), 0, 1) * top
    x = r * np.cos(a) - c
    y = np.where(s > 1 - foot, spring * (1 - s) / foot, spring + r * np.sin(a))
    return np.stack([np.sign(np.asarray(t) - 0.5) * x, y], -1)


def truss_arch(n=54):
    t = np.linspace(0, 1, n + 1)
    p = ogive(t)
    tan = np.gradient(p, axis=0)
    out = np.stack([-tan[:, 1], tan[:, 0]], -1)
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    def chord(o, z):
        q = p + out * o
        return np.stack([q[:, 0], q[:, 1], np.full(n + 1, z)], -1)
    corner = [chord(0.0, -0.45), chord(0.0, 0.45), chord(0.95, 0.45), chord(0.95, -0.45)]
    parts = [bars(c[:-1], c[1:], 0.085) for c in corner]
    for k in range(4):
        a, b = corner[k], corner[(k + 1) % 4]
        parts.append(bars(a, b, 0.035))
        parts.append(bars(a[:-1:2], b[1::2], 0.03))
        parts.append(bars(b[1:-1:2], a[2::2], 0.03))
    led = chord(-0.12, 0.0)
    return merge(parts), bars(led[:-1], led[1:], 0.07, t[:-1], t[1:])


def brilliant():
    """A brilliant-cut stone, flat facets, girdle radius 1."""
    def ring(n, r, y, off=0.0):
        a = (np.arange(n) + off) * math.tau / n
        return np.stack([r * np.sin(a), np.full(n, y), r * np.cos(a)], -1)
    rows = [np.array([[0, 0.52, 0]]), ring(8, 0.52, 0.52), ring(8, 0.82, 0.30, 0.5), ring(16, 1.0, 0.03, 0.5),
            ring(16, 1.0, -0.05, 0.5), ring(8, 0.56, -0.62, 0.5), np.array([[0, -1.22, 0]])]
    tris = []
    for a, b in zip(rows[:-1], rows[1:]):
        na, nb = len(a), len(b)
        ang = lambda q: np.unwrap(np.arctan2(q[:, 0], q[:, 2])) if len(q) > 1 else np.zeros(1)
        aa, ab = ang(a) % math.tau, ang(b) % math.tau
        i = j = 0
        a, b, aa, ab = a[np.argsort(aa)], b[np.argsort(ab)], np.sort(aa), np.sort(ab)
        while i < na or j < nb:        # zip the two rings together by angle
            nxt_a = aa[(i + 1) % na] + math.tau * ((i + 1) // na) if i < na and na > 1 else 1e9
            nxt_b = ab[(j + 1) % nb] + math.tau * ((j + 1) // nb) if j < nb and nb > 1 else 1e9
            if nxt_a > 1e8 and nxt_b > 1e8:
                break
            if nxt_a <= nxt_b:
                tris.append((a[i % na], b[j % nb], a[(i + 1) % na]))
                i += 1
            else:
                tris.append((a[i % na], b[j % nb], b[(j + 1) % nb]))
                j += 1
    t = np.array(tris)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    flip = np.sum(n * t.mean(1), axis=1) < 0
    t[flip] = t[flip][:, ::-1]
    p = t.reshape(-1, 3).astype("f4")
    return flat_shaded(Mesh(p, p, np.zeros((len(p), 2), "f4"), np.arange(len(p), dtype="u4")))


class Lasers(Scene):
    name = "lasers"
    label = "Laser Cathedral"
    category = "Abstract"
    energy = (0.4, 1.0)
    params = (
        Param("beams", "Beams", 0.7),
        Param("spread", "Spread", 0.5),
        Param("haze", "Haze", 0.55),
        Param("sheets", "Laser sheets", 0.6),
        Param("heads", "Moving heads", 0.6),
        Param("speed", "Scan speed", 0.5),
    )
    palettes = ("Neon Tokyo", "Aurora", "Ultraviolet", "Acid")
    env = "neon"
    look = dict(bloom=0.17, exposure=1.0, vignette=0.4, aberration=0.016)

    def setup(self):
        g = self.gfx
        self.smoke = smoke_volume(g)
        self.solid = g.program("scenes/lasers.vert", "scenes/lasers.frag")
        self.beam = g.program("scenes/lasers_beam.vert", "scenes/lasers_beam.frag")
        self.sheet = g.program("scenes/lasers_sheet.vert", "scenes/lasers_sheet.frag")
        self.plane = g.program("scenes/lasers_plane.vert", "scenes/lasers_plane.frag")
        truss, led = truss_arch()
        inst = np.array([[0, 0, 7.0 - 5.5 * k, k] for k in range(ARCHES)], "f4")
        fmt = dict(inst_format="4f", inst_attrs=("in_i",))
        self.arch = g.mesh(truss, instances=inst, **fmt)
        self.strip = g.mesh(led, instances=inst, **fmt)
        steps = [(9.0, 0), (9.0, .5), (7.4, .5), (7.4, 1.0), (5.8, 1.0), (5.8, 1.5), (4.2, 1.5), (4.2, 2.0), (0, 2.0)]
        self.stage = g.mesh(lathe(steps, 12), instances=[[0, 0, CRYSTAL[2], 0]], **fmt)
        stone = brilliant()
        n = stone.normals[::3]
        self.facets = np.unique(np.round(np.c_[n, np.sum(n * stone.positions[::3], 1)], 3), axis=0).astype("f4")[:80]
        self.stone = g.mesh(stone, instances=[[0, 0, 0, 0]], **fmt)
        # A halo of mirror prisms round the stone.
        n = 64
        a = np.arange(n) * math.tau / n
        c = np.stack([np.cos(a), np.sin(a), 0 * a], -1)
        w = np.stack([-np.sin(a), np.cos(a), 0 * a], -1) * 0.034
        self.halo = g.mesh(bars(c - w, c + w, 0.03), instances=[[0, 0, 0, 0]], **fmt)

        self.cur = self.prev = 0
        self.section, self.morph = -1, 1.0
        self.phase = 0.0
        self.since_drop, self.last_drop = 99.0, 0.0
        self.presence = 0.0
        self.punch = Spring(0, 130, 13)
        self.recoil = Spring(0, 50, 8)

    def _direct(self, a):
        """Choose the beam formation: a new one every 4 bars, the crystal burst on a drop."""
        self.since_drop += a.dt
        if a.drop > 0.8 and self.last_drop <= 0.8 and self.since_drop > 3:
            self.since_drop, self.cur, self.prev, self.morph = 0.0, 3, 3, 1.0
            self.section = a.beat_count // 16
        self.last_drop = a.drop
        section = a.beat_count // 16
        if section != self.section and self.since_drop > 3.5:
            self.prev, self.cur = self.cur, ORDER[section % len(ORDER)]
            self.section, self.morph = section, 0.0
        self.morph = min(1.0, self.morph + a.dt * a.bpm / 60 / 3)

    def update(self, a, flow):
        self._direct(a)
        self.presence = max(damp(self.presence, 0.0, 1.4, a.dt), min(1.0, a.kick))
        k = self.punch.step(a.kick, a.dt)
        r = self.recoil.step(math.exp(-self.since_drop * 3), a.dt)
        self.phase += a.dt * (0.35 + 0.9 * a.energy + 1.6 * a.buildup ** 2) * (0.3 + 1.4 * self.p.speed)
        m = self.morph
        burst = 1 - math.exp(-self.since_drop * 5.0) if self.since_drop < 8 else 1.0
        converge = smoothstep(0.1, 1.0, a.buildup) ** 1.4
        self.u = dict(
            u_form=(float(self.prev), float(self.cur), m * m * m * (m * (6 * m - 15) + 10), burst),
            u_ctl=(self.phase, converge, 0.45 + 1.1 * self.p.spread + 0.12 * k, self.p.haze),
            u_amt=(self.p.beams, self.p.sheets, self.p.heads, 0.45 + 0.55 * a.energy + 0.5 * k * self.presence),
            u_crystal=tuple(CRYSTAL), u_burst=math.exp(-self.since_drop * 1.1))
        tilt = translate(*CRYSTAL + [0, 0.25 * math.sin(flow * 0.4), 0])
        turn = flow * 0.35
        self.m_stone = tilt @ rotate((0, 1, 0), turn) @ rotate((1, 0, 0.3), 0.22 * math.sin(flow * 0.3)) \
            @ scale(3.7 * (1 + 0.07 * k + 0.25 * r))
        self.m_halo = [tilt @ rotate((0, 1, 0), flow * w) @ rotate((1, 0, 0), i * 1.05 + flow * v) @ scale(s * (1 + 0.05 * k + 0.35 * r))
                       for i, (w, v, s) in enumerate(((0.21, 0.13, 5.0), (-0.16, 0.19, 5.8)))]
        c = self.cam
        c.fov = 62 - 3 * k * self.presence + 9 * r - 5 * a.buildup
        c.far = 140.0
        c.pos = np.array([2.6 * math.sin(flow * 0.09), 2.3 + 0.8 * math.sin(flow * 0.07), 11.5 - 3.0 * a.buildup + 2.0 * r])
        c.target = np.array([0.8 * math.sin(flow * 0.06), 6.9, -13.0])
        c.up = (0.07 * math.sin(flow * 0.08), 1, 0)

    def _world(self, flip):
        g, eye = self.gfx, np.eye(4)
        g.state(depth=True)
        self.plane.set(u_kind=1.0, u_flip=flip)
        g.points(self.plane, 6, mode=moderngl.TRIANGLES)
        s = self.solid.set(u_flip=flip, u_model=eye, u_kind=0.0)
        self.arch.draw(s)
        s.set(u_kind=1.0)
        self.strip.draw(s)
        s.set(u_kind=2.0)
        self.stage.draw(s)
        s.set(u_kind=3.0, u_model=self.m_stone)
        self.stone.draw(s)
        s.set(u_kind=4.0)
        for m in self.m_halo:
            s.set(u_model=m)
            self.halo.draw(s)
        g.state(depth=True, blend="add", depth_write=False)
        for sh, verts, count in ((self.sheet, 6 * 20, SHEETS), (self.beam, 6, BEAMS + HEADS)):
            sh.set(u_flip=flip)
            g.instanced(sh, verts, count)

    def render(self, target):
        g = self.gfx
        self.solid.set(u_stone=self.m_stone, u_facets=np.resize(self.facets, (80, 4)).reshape(-1), u_nfacets=len(self.facets))
        for sh in (self.solid, self.beam, self.sheet, self.plane):
            sh.set(**self.u)
            sh.tex(u_smoke=self.smoke)
        self._world(-1.0)
        g.state(depth=True, blend="premul")
        self.plane.set(u_kind=0.0)
        g.points(self.plane, 6, mode=moderngl.TRIANGLES)
        self._world(1.0)
