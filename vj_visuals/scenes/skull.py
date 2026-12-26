"""Skull: a chrome skull with a living circuit engraved in the bone. Kicks crack it, the drop shatters it."""
import math
from pathlib import Path

import moderngl
import numpy as np

from ..core import geometry
from ..core.mathx import Spring, damp, rotate, smoothstep, translate
from ..core.scene import Param, Scene

ASSETS = Path(__file__).resolve().parent.parent / "assets"
JAW_PIVOT = (0.0, -0.215, 0.05)
FMT, ATTRS = "3f 3f 3f 4f 3f", ("in_pos", "in_normal", "in_shade", "in_shard", "in_shard_dir")


def load_baked(name):
    """(positions, normals, shade[ao, cavity], part, triangles) of a mesh baked by tools/bake_skull.py, mirrored to both sides."""
    with np.load(ASSETS / name) as z:
        q = np.cumsum(z["pos"], axis=1, dtype=np.uint16).T
        p = z["lo"] + q / 65535.0 * (z["hi"] - z["lo"])
        n, t = z["nor"].T / 127.0, np.cumsum(z["tri"], axis=1).T
        s, part = z["shade"].T / 255.0, z["part"].astype(np.int64)
    flip = np.array([-1.0, 1, 1])
    return (np.concatenate([p, p * flip]).astype("f4"), np.concatenate([n, n * flip]).astype("f4"),
            np.concatenate([s, s]).astype("f4"), np.concatenate([part, part]), np.concatenate([t, t[:, ::-1] + len(p)]))


def shatter(p, part, tri, shards, rng):
    """Give every triangle a shard; vertices on a fracture are duplicated. -> vertex index per new vertex, triangles, shard per
    new vertex, shard centres. Teeth stay whole."""
    c = p[tri].mean(1)
    c = c + 0.018 * np.sin(c[:, [1, 2, 0]] * 41) + 0.012 * np.sin(c[:, [2, 0, 1]] * 97)     # ragged edges
    bone = part[tri[:, 0]] < 2
    seeds = c[rng.choice(np.flatnonzero(bone), shards, replace=False)]
    best = np.empty(len(c), np.int64)
    for i in range(0, len(c), 16384):
        b = c[i:i + 16384]
        best[i:i + 16384] = np.argmin((seeds ** 2).sum(1) - 2 * b @ seeds.T, axis=1)
    jaw = part[tri[:, 0]] % 2 == 1                                          # never span the two bones
    best = best + shards * jaw
    tooth = 2 * shards + part[tri[:, 0]] * 2 + (c[:, 0] > 0)
    best = np.where(bone, best, tooth)
    key, tri2 = np.unique(tri.astype(np.int64) * 4096 + best[:, None], return_inverse=True)
    vert, shard = key // 4096, key % 4096
    n = np.maximum(np.bincount(shard, minlength=4096), 1)
    centre = np.stack([np.bincount(shard, p[vert, k], minlength=4096) / n for k in range(3)], 1)
    return vert, tri2.reshape(-1, 3), shard, centre


class Skull(Scene):
    name = "skull"
    label = "Skull"
    category = "Models"
    energy = (0.3, 1.0)
    params = (
        Param("finish", "Obsidian / chrome / gold", 0.5),
        Param("lines", "Engraving", 0.6),
        Param("shatter", "Shatter", 0.6),
        Param("glitch", "Glitch", 0.5),
        Param("jaw", "Jaw", 0.55),
        Param("halo", "Halo", 0.6),
    )
    palettes = ("Neon Tokyo", "Gold Noir", "Ultraviolet", "Crimson")
    env = "studio"
    look = dict(bloom=0.13, exposure=1.05, vignette=0.5)

    def setup(self):
        g, rng = self.gfx, np.random.default_rng(7)
        p, n, s, part, tri = load_baked("skull.npz")
        vert, tri, shard, centre = shatter(p, part, tri, 170, rng)
        part = part[vert]
        kind = np.where(part < 2, 0.0, 1.0)
        jaw = np.where((part == 1) | (part >= 10), 1.0, 0.0)
        out = centre * (1.0, 0.75, 1.25) + rng.normal(0, 0.16, centre.shape)
        out /= np.linalg.norm(out, axis=1, keepdims=True) + 1e-6
        data = np.concatenate([p[vert], n[vert], s[vert], (kind + 2 * jaw)[:, None], centre[shard],
                               rng.random(4096)[shard][:, None], out[shard]], 1).astype("f4")
        vbo, ibo = self.ctx.buffer(data.tobytes()), self.ctx.buffer(tri.astype("u4").tobytes())

        def vao(prog):
            fmt = " ".join(f if a in prog.program else f"{int(f[0]) * 4}x" for f, a in zip(FMT.split(), ATTRS))
            return self.ctx.vertex_array(prog.program, [(vbo, fmt, *(a for a in ATTRS if a in prog.program))], ibo)

        self.bone = g.program("scenes/skull.vert", "scenes/skull.frag")
        self.caster = g.program("scenes/skull.vert", "scenes/skull_shadow.frag", defines={"SHADOW": 1})
        self.v_bone, self.v_caster = vao(self.bone), vao(self.caster)
        self.shadow = g.shadow_map(1024)
        self.bg = g.fullscreen("scenes/skull_bg.frag")
        self.core = g.program("scenes/skull_core.vert", "scenes/skull_core.frag")
        self.core_mesh = g.mesh(geometry.icosphere(4))
        self.eye = g.program("scenes/skull_eye.vert", "scenes/skull_eye.frag")
        self.dust = g.program("scenes/skull_dust.vert", "scenes/skull_dust.frag")
        pick = rng.choice(len(p), 128 * 96)
        self.seeds = g.data_texture(np.concatenate([p[pick], rng.random((len(pick), 1))], 1).reshape(96, 128, 4))

        self.jaw, self.nod, self.crack = Spring(0, 160, 15), Spring(0, 90, 10), Spring(0, 150, 13)
        self.punch = Spring(0, 60, 9)
        self.burst_t, self.wave_t, self.cut, self.cut_id = 99.0, 99.0, 0.0, 0
        self.peak = 0.3
        self.prev = (0.0, 0.0, 0.0)

    def update(self, a, flow):
        dt, p = a.dt, self.p
        kick0, snare0, drop0 = self.prev
        self.prev = (a.kick, a.snare, a.drop)
        self.burst_t += dt
        self.wave_t += dt
        if a.drop > drop0 + 0.3 and self.burst_t > 4.2:
            self.burst_t = 0.0
        if a.kick > kick0 + 0.25:
            self.wave_t = 0.0
        if a.snare > snare0 + 0.2:
            self.cut_id += 1
        self.cut = a.snare
        self.peak = damp(self.peak, a.energy, 2.0, dt)
        hot = smoothstep(0.45, 0.95, self.peak)

        # Burst: out fast, hang, then every shard flies home at its own moment (staggered in the shader).
        t = self.burst_t
        self.out = (1 - math.exp(-4.5 * t)) * (1 - smoothstep(3.6, 4.2, t)) if t < 4.2 else 0.0
        self.home = max(0.0, min(1.0, (t - 1.5) / 2.1))

        jaw = self.jaw.step((0.03 + 0.20 * a.bass + 0.16 * a.kick + 0.10 * a.buildup) * p.jaw * 1.5, dt)
        nod = self.nod.step(a.kick, dt)
        self.crack_x = self.crack.step(a.kick * hot + 0.5 * a.buildup ** 2 * (0.6 + 0.4 * a.snare), dt)
        punch = self.punch.step(1.0 if t < 0.35 else 0.0, dt)

        yaw = 0.62 * math.sin(flow * 0.31) + 0.28 * math.sin(flow * 0.137 + 1.0)
        pitch = 0.05 * math.sin(flow * 0.23) - 0.05 + 0.055 * nod - 0.10 * a.buildup
        roll = 0.05 * math.sin(flow * 0.19 + 2)
        self.head = (translate(0, 0.03 * math.sin(flow * 0.5), 0) @ rotate((0, 1, 0), yaw)
                     @ rotate((1, 0, 0), pitch) @ rotate((0, 0, 1), roll))
        q = translate(*JAW_PIVOT)
        self.jaw_m = q @ rotate((1, 0, 0), max(0.0, jaw)) @ translate(*(-np.array(JAW_PIVOT)))

        self.cam.fov = 32
        d = 4.75 - 0.35 * hot - 0.30 * a.buildup + 0.06 * nod + 0.9 * punch
        self.cam.orbit(0.12 * math.sin(flow * 0.17), 0.02 + 0.09 * math.sin(flow * 0.13 + 0.6) - 0.05 * hot, d, (0, -0.03, 0))
        self.cam.up = (0.05 * math.sin(flow * 0.21), 1, 0)
        self.cam.near, self.cam.far = 0.3, 30.0

    def render(self, target):
        p, g = self.p, self.gfx
        u = dict(u_head=self.head, u_jaw=self.jaw_m, u_out=self.out, u_home=self.home, u_age=min(self.burst_t, 9.0),
                 u_crack=max(0.0, self.crack_x) * p.shatter, u_shatter=p.shatter,
                 u_slice=(self.cut * p.glitch, float(self.cut_id % 997)), u_finish=p.finish, u_lines=p.lines,
                 u_halo=p.halo, u_wave=self.wave_t, u_peak=self.peak)
        light = np.array([-0.75, 0.95, 0.75])
        m = self.shadow.begin(light, radius=1.6)
        self.caster.set(u_light=m, **u)
        self.v_caster.render()

        target.use()
        self.bg.run(target, **u)
        g.state(depth=True)
        self.core.set(**u)
        self.core_mesh.draw(self.core)
        self.bone.set(u_shadow_mat=m, u_key=light / np.linalg.norm(light), **u).tex(u_shadow=self.shadow.tex)
        self.v_bone.render()
        g.state(depth=True, blend="add", depth_write=False)
        self.eye.set(**u)
        g.instanced(self.eye, 6, 2)
        self.dust.set(**u).tex(u_seeds=self.seeds)
        g.points(self.dust, 128 * 96)
        g.state(depth=True)
