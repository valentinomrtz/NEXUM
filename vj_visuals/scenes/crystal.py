"""Crystal: a burst of quartz points, ray-traced inside, that shatters on the drop and heals."""
import math
from itertools import combinations

import numpy as np

from ..core import mathx
from ..core.geometry import Mesh
from ..core.mathx import Spring, damp, normalize, smoothstep
from ..core.scene import Param, Scene

MAX_PLANES = 20


def polytope(planes, n_side):
    """Convex solid {x : n.x <= d}. Returns (used plane rows, [(plane index, CCW corner loop)])."""
    trip = np.array(list(combinations(range(len(planes)), 3)))
    A, b = planes[trip][:, :, :3], planes[trip][:, :, 3]
    ok = np.abs(np.linalg.det(A)) > 1e-5
    v = np.linalg.solve(A[ok], b[ok][..., None])[..., 0]
    v = v[np.all(v @ planes[:, :3].T <= planes[:, 3] + 1e-6, axis=1)]
    v = v[np.unique(np.round(v, 5), axis=0, return_index=True)[1]]
    faces = []
    for i, (*n, d) in enumerate(planes):
        f = v[np.abs(v @ n - d) < 2e-5]
        if len(f) < 3:
            continue
        x = normalize(np.cross(n, (0, 1, 0) if abs(n[1]) < 0.9 else (1, 0, 0)))
        q = f - f.mean(0)
        faces.append((i, f[np.argsort(np.arctan2(q @ np.cross(n, x), q @ x))]))
    used = [i for i, _ in faces]
    return planes[used], sum(i < n_side for i in used), [f for _, f in faces], v


def quartz(rng, base, axis, length, radius):
    """Hexagonal prism with an uneven six-sided termination, as half-spaces."""
    axis = normalize(axis)
    u = normalize(np.cross(axis, (0.3, 1, 0.2)))
    w, a0, planes = np.cross(axis, u), rng.uniform(0, 1), []
    tip = base + axis * length
    for k in range(6):
        a = a0 + k * math.pi / 3 + rng.uniform(-0.09, 0.09)
        r = u * math.cos(a) + w * math.sin(a)
        planes.append((*r, r @ base + radius * rng.uniform(0.80, 1.06)))
        n = normalize(r * rng.uniform(0.74, 0.92) + axis * 0.55)
        planes.append((*n, n @ (tip + axis * radius * (0.0 if k % 2 else 0.22) * rng.uniform(0.6, 1.2))))
    planes.append((*-axis, -axis @ base))
    return np.array(planes)


class Crystal(Scene):
    name = "crystal"
    label = "Crystal"
    category = "Models"
    energy = (0.1, 1.0)
    params = (
        Param("glow", "Inner light", 0.55),
        Param("fire", "Dispersion", 0.5),
        Param("fracture", "Fracture", 0.7),
        Param("shards", "Shards", 0.7),
        Param("tint", "Glass tint", 0.5),
        Param("spin", "Spin", 0.5),
    )
    palettes = ("Neon Tokyo", "Ice", "Aurora", "Ultraviolet", "Toxic Rose")
    env = "studio"
    look = dict(bloom=0.15, exposure=1.0)

    N_SHARDS = 46

    def setup(self):
        rng = np.random.default_rng(11)
        solids = []                                        # (planes, base, tip, radius, pieces)
        solids.append((quartz(rng, np.array([0, -.5, 0]), (0.10, 1, 0.05), 3.1, .46), (0, -.5, 0), (.31, 2.6, .15), .46, 13))
        for ring, (n, tilt, lo, hi, rad) in enumerate((
                (6, 0.60, 1.7, 2.7, .29), (9, 1.18, 1.1, 2.2, .22), (6, 2.0, 0.9, 1.7, .22), (12, 0.95, .8, 1.7, .11))):
            for k in range(n):
                a, t = (k + 0.5 * ring + rng.uniform(-.16, .16)) * math.tau / n, tilt + rng.uniform(-.26, .26)
                axis = np.array([math.sin(a) * math.sin(t), math.cos(t), math.cos(a) * math.sin(t)])
                ln, r = rng.uniform(lo, hi), rad * rng.uniform(.7, 1.3)
                base = axis * .12
                solids.append((quartz(rng, base, axis, ln, r), base, base + axis * ln, r, 6 if r > .16 else 3))
        self.n_cluster = len(solids)
        for _ in range(self.N_SHARDS):
            s = 0.035 + 0.13 * rng.random() ** 2.5
            ax = normalize(rng.normal(size=3))
            n = np.array([normalize(rng.normal(size=3)) for _ in range(9)])
            n = np.concatenate([n, -n.mean(0, keepdims=True) / np.linalg.norm(n.mean(0)), [ax, -ax]])
            n /= np.linalg.norm(n, axis=1, keepdims=True)
            d = s * (rng.uniform(.7, 1.0, len(n)) + 1.5 * np.abs(n @ ax))
            solids.append((np.column_stack([n, d]), -ax * s, ax * s, s, 1))

        pos, nor, uv, idx = [], [], [], []
        piece_rows, solid_rows, count = [], [], 0
        for sid, (planes, base, tip, radius, n_pieces) in enumerate(solids):
            whole, _, _, verts = polytope(planes, len(planes))
            row = np.zeros((MAX_PLANES + 4, 4), "f4")
            row[:len(whole)] = whole
            row[MAX_PLANES] = (*base, radius)
            row[MAX_PLANES + 1] = (*tip, len(whole))
            solid_rows.append(row)
            # Voronoi fracture: each piece is the solid cut by the bisectors to the other seeds.
            w = rng.dirichlet(np.full(len(verts), .45), n_pieces)
            seeds = w @ verts if n_pieces > 1 else np.zeros((1, 3))
            for i, s in enumerate(seeds):
                cut = [(*normalize(o - s), normalize(o - s) @ (o + s) / 2) for j, o in enumerate(seeds) if j != i]
                used, n_ext, faces, v = polytope(np.array([*planes, *cut]), len(planes))
                pid = len(piece_rows)
                row = np.zeros((MAX_PLANES + 4, 4), "f4")
                row[:min(len(used), MAX_PLANES)] = used[:MAX_PLANES]
                row[MAX_PLANES] = (*v.mean(0), sid)
                row[MAX_PLANES + 1] = (*normalize(rng.normal(size=3)), rng.random())
                row[MAX_PLANES + 2] = (min(len(used), MAX_PLANES), n_ext, sid >= self.n_cluster, rng.random())
                piece_rows.append(row)
                for f, (loop, pl) in enumerate(zip(faces, used)):
                    m = len(loop)
                    pos.append(loop)
                    nor.append(np.tile(pl[:3], (m, 1)))
                    uv.append(np.tile((pid, f), (m, 1)))
                    idx += [(count, count + a, count + a + 1) for a in range(1, m - 1)]
                    count += m
        g = self.gfx
        self.mesh = g.mesh(Mesh(np.concatenate(pos), np.concatenate(nor), np.concatenate(uv), np.array(idx).reshape(-1)))
        self.pieces, self.solids = g.data_texture(np.stack(piece_rows)), g.data_texture(np.stack(solid_rows))
        self.glass = g.program("scenes/crystal.vert", "scenes/crystal.frag")
        self.solid = g.program("scenes/crystal.vert", "void main() {\n}")
        self.bg = g.fullscreen("scenes/crystal_bg.frag")
        self.dust = g.program("scenes/crystal_dust.vert", "scenes/crystal_dust.frag")
        self.pulse, self.yaw, self.age, self.crack = Spring(0, 110, 11), 0.4, 9.0, 0.0

    def update(self, a, flow):
        p = self.p
        k = self.pulse.step(a.kick, a.dt)
        if a.drop > 0.93 and self.age > 2:
            self.age = 0.0
        self.age += a.dt
        # shatter fast, hang, then heal
        burst = (1 - math.exp(-self.age * 6)) * (1 - smoothstep(1.1, 4.6, self.age))
        self.crack = damp(self.crack, max(a.buildup, 0.8 * a.kick * a.energy, burst), 9, a.dt)
        self.yaw += a.dt * p.spin * (0.10 + 0.22 * a.energy + 0.9 * a.buildup ** 2 + 0.25 * a.kick)
        tilt = 0.16 * math.sin(flow * 0.17)
        shake = 0.02 * a.buildup ** 2 * math.sin(a.time * 47)
        self.model = (mathx.rotate((0, 1, 0), self.yaw) @ mathx.rotate((1, 0, 0.3), tilt + shake)
                      @ mathx.scale(1 + 0.05 * k + 0.05 * a.bass))
        dist = 6.3 + 0.7 * math.sin(flow * 0.13) - 1.0 * smoothstep(0, 1, a.buildup) - 0.25 * k + 1.1 * burst
        self.cam.orbit(0.35 * math.sin(flow * 0.09), 0.20 + 0.22 * math.sin(flow * 0.11 + 1), dist, (0.0, 0.55, 0))
        self.cam.up = (0.10 * math.sin(flow * 0.07), 1, 0)
        self.cam.fov = 40
        self.u = dict(u_model=self.model, u_burst=burst * p.fracture, u_crack=self.crack * min(1, 1.6 * p.fracture),
                      u_glow=p.glow, u_fire=p.fire, u_shards=p.shards, u_tint=p.tint, u_age=self.age,
                      u_flash=math.exp(-self.age * 2.2))

    def render(self, target):
        self.bg.run(target, **self.u)
        self.gfx.state(depth=True, cull=True)
        # depth first, so the expensive glass shader runs once per pixel
        self.ctx.depth_func = "<="
        target.fbo.color_mask = (False,) * 4
        self.solid.set(**self.u).tex(u_pieces=self.pieces, u_solids=self.solids)
        self.mesh.draw(self.solid)
        target.fbo.color_mask = (True,) * 4
        self.glass.set(**self.u).tex(u_pieces=self.pieces, u_solids=self.solids)
        self.mesh.draw(self.glass)
        self.ctx.depth_func = "<"
        self.gfx.state(depth=True, blend="add", depth_write=False)
        self.dust.set(u_glints=self.n_cluster, **self.u).tex(u_solids=self.solids)
        self.gfx.points(self.dust, self.n_cluster + 260)
