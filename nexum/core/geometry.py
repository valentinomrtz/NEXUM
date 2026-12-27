"""Procedural meshes. All return a Mesh with float32 positions/normals/uvs
and uint32 triangle indices (CCW front faces)."""
from dataclasses import dataclass

import numpy as np


@dataclass
class Mesh:
    positions: np.ndarray
    normals: np.ndarray
    uvs: np.ndarray
    indices: np.ndarray

    def transformed(self, m):
        m = np.asarray(m, dtype=np.float64)
        p = self.positions @ m[:3, :3].T + m[:3, 3]
        n = self.normals @ np.linalg.inv(m[:3, :3])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        idx = self.indices
        if np.linalg.det(m[:3, :3]) < 0:
            idx = idx.reshape(-1, 3)[:, ::-1].reshape(-1)
        return Mesh(p.astype("f4"), n.astype("f4"), self.uvs, idx)


def merge(meshes):
    pos, nor, uvs, idx, base = [], [], [], [], 0
    for m in meshes:
        pos.append(m.positions)
        nor.append(m.normals)
        uvs.append(m.uvs)
        idx.append(m.indices + base)
        base += len(m.positions)
    return Mesh(np.concatenate(pos), np.concatenate(nor), np.concatenate(uvs), np.concatenate(idx).astype("u4"))


def compute_normals(positions, indices):
    """Smooth area-weighted vertex normals."""
    f = indices.reshape(-1, 3)
    a, b, c = positions[f[:, 0]], positions[f[:, 1]], positions[f[:, 2]]
    fn = np.cross(b - a, c - a)
    n = np.zeros_like(positions, dtype=np.float64)
    for k in range(3):
        for d in range(3):
            n[:, d] += np.bincount(f[:, k], fn[:, d], minlength=len(positions))
    return (n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)).astype("f4")


def flat_shaded(mesh):
    """Duplicate vertices so every triangle has its own face normal."""
    p = mesh.positions[mesh.indices]
    uv = mesh.uvs[mesh.indices]
    t = p.reshape(-1, 3, 3)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    return Mesh(p.astype("f4"), np.repeat(n, 3, axis=0).astype("f4"), uv, np.arange(len(p), dtype="u4"))


def grid(nu, nv, wrap_u=False, wrap_v=False):
    """Triangle indices of an (nu+1)x(nv+1) vertex grid laid out [iu, iv]."""
    i, j = np.meshgrid(np.arange(nu), np.arange(nv), indexing="ij")
    a = i * (nv + 1) + j
    b, c, d = a + (nv + 1), a + (nv + 2), a + 1
    return np.stack([a, b, c, a, c, d], axis=-1).reshape(-1).astype("u4")


def parametric(fn, nu, nv):
    """Mesh from fn(u,v)->(...,3) with u,v in 0..1; normals by differences."""
    u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij")
    e = 1e-4
    p = fn(u, v)
    n = np.cross(fn(u + e, v) - fn(u - e, v), fn(u, v + e) - fn(u, v - e))
    ln = np.linalg.norm(n, axis=-1, keepdims=True)
    n = np.where(ln > 1e-14, n / np.maximum(ln, 1e-14), p / (np.linalg.norm(p, axis=-1, keepdims=True) + 1e-12))
    uv = np.stack([u, v], axis=-1)
    return Mesh(p.reshape(-1, 3).astype("f4"), n.reshape(-1, 3).astype("f4"),
                uv.reshape(-1, 2).astype("f4"), grid(nu, nv))


def plane(size=1.0, nu=1, nv=1):
    """XZ plane facing +Y."""
    return parametric(lambda u, v: np.stack([(v - .5) * size, 0 * u, (u - .5) * size], -1), nu, nv)


def sphere(radius=1.0, nu=64, nv=32):
    def f(u, v):
        a, b = u * 2 * np.pi, v * np.pi
        return radius * np.stack([np.sin(b) * np.sin(a), np.cos(b) * np.ones_like(a), np.sin(b) * np.cos(a)], -1)
    m = parametric(f, nu, nv)
    m.normals = (m.positions / radius).astype("f4")
    f3 = m.indices.reshape(-1, 3)[:, ::-1]
    # keep CCW outward
    a, b, c = (m.positions[f3[:, k]] for k in range(3))
    out = np.sum(np.cross(b - a, c - a) * (a + b + c), axis=1).sum() > 0
    m.indices = (f3 if out else f3[:, ::-1]).reshape(-1).copy()
    return m


def torus(R=1.0, r=0.3, nu=96, nv=32):
    def f(u, v):
        a, b = u * 2 * np.pi, v * 2 * np.pi
        return np.stack([(R + r * np.cos(b)) * np.cos(a), (R + r * np.cos(b)) * np.sin(a), r * np.sin(b)], -1)
    return parametric(f, nu, nv)


def tube(curve, radius, nu=256, nv=16, closed=True):
    """Tube along curve(t in 0..1)->(...,3) using parallel-transport frames.
    `radius` is a float or fn(t)."""
    t = np.linspace(0, 1, nu + 1)
    p = curve(t)
    e = 1e-4
    tan = curve(t + e) - curve(t - e)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    n = np.zeros_like(p)
    ref = np.array([0.0, 1, 0]) if abs(tan[0][1]) < 0.9 else np.array([1.0, 0, 0])
    n[0] = np.cross(tan[0], ref)
    n[0] /= np.linalg.norm(n[0])
    for i in range(1, nu + 1):
        q = n[i - 1] - tan[i] * np.dot(n[i - 1], tan[i])
        n[i] = q / np.linalg.norm(q)
    b = np.cross(tan, n)
    if closed:  # spread the residual twist so the seam closes
        ang = np.arctan2(np.dot(n[-1], b[0]), np.dot(n[-1], n[0]))
        a = -ang * t[:, None]
        n, b = n * np.cos(a) + b * np.sin(a), b * np.cos(a) - n * np.sin(a)
    r = radius(t)[:, None, None] if callable(radius) else radius
    v = np.linspace(0, 2 * np.pi, nv + 1)
    ring = n[:, None] * np.cos(v)[None, :, None] + b[:, None] * np.sin(v)[None, :, None]
    pos = p[:, None] + ring * r
    uu, vv = np.meshgrid(t, v / (2 * np.pi), indexing="ij")
    return Mesh(pos.reshape(-1, 3).astype("f4"), ring.reshape(-1, 3).astype("f4"),
                np.stack([uu, vv], -1).reshape(-1, 2).astype("f4"), grid(nu, nv))


def torus_knot(p=2, q=3, R=1.0, r=0.4, tube_radius=0.16, nu=512, nv=24):
    def c(t):
        a = t * 2 * np.pi
        k = R + r * np.cos(q * a)
        return np.stack([k * np.cos(p * a), k * np.sin(p * a), r * np.sin(q * a)], -1)
    return tube(c, tube_radius, nu, nv)


def lathe(profile, nu=96):
    """Revolve an (N,2) polyline of (radius, y) around Y, hard profile edges
    kept crisp by duplicating rings."""
    prof = np.asarray(profile, dtype=np.float64)
    parts = []
    a = np.linspace(0, 2 * np.pi, nu + 1)
    for (r0, y0), (r1, y1) in zip(prof[:-1], prof[1:]):
        d = np.array([r1 - r0, y1 - y0])
        ln = np.linalg.norm(d)
        if ln < 1e-9:
            continue
        nr, ny = d[1] / ln, -d[0] / ln
        ring = np.stack([np.sin(a), np.cos(a)], -1)
        p0 = np.stack([r0 * ring[:, 0], np.full_like(a, y0), r0 * ring[:, 1]], -1)
        p1 = np.stack([r1 * ring[:, 0], np.full_like(a, y1), r1 * ring[:, 1]], -1)
        pos = np.stack([p0, p1], 1).reshape(-1, 3)
        nor = np.repeat(np.stack([nr * ring[:, 0], np.full_like(a, ny), nr * ring[:, 1]], -1), 2, axis=0)
        uv = np.stack([np.repeat(a / (2 * np.pi), 2), np.tile([0.0, 1.0], nu + 1)], -1)
        parts.append(Mesh(pos.astype("f4"), nor.astype("f4"), uv.astype("f4"), grid(nu, 1)))
    return merge(parts)


def rounded_box(sx=1.0, sy=1.0, sz=1.0, bevel=0.08, seg=3):
    """Box with rounded edges (full size sx,sy,sz)."""
    half = np.array([sx, sy, sz]) / 2
    n = 2 * seg + 1
    k = np.linspace(-1, 1, n + 1)
    parts = []
    for ax in range(3):
        for sgn in (-1, 1):
            u, v = np.meshgrid(k, k, indexing="ij")
            c = np.zeros((n + 1, n + 1, 3))
            c[..., ax] = sgn
            c[..., (ax + 1) % 3], c[..., (ax + 2) % 3] = u, v
            # corner samples hug the bevel, the middle span is the flat face
            q = np.sign(c) * np.where(np.abs(c) >= 1 / n - 1e-9, 1.0, 0.0)
            off = np.where(np.abs(c) >= 1 / n - 1e-9, (np.abs(c) - 1 / n) / (1 - 1 / n), 0.0) * np.sign(c)
            off[..., ax] = sgn
            d = off / np.linalg.norm(off, axis=-1, keepdims=True)
            pos = q * (half - bevel) + d * bevel
            idx = grid(n, n)
            if sgn < 0:
                idx = idx.reshape(-1, 3)[:, ::-1].reshape(-1)
            uv = np.stack([(u + 1) / 2, (v + 1) / 2], -1)
            parts.append(Mesh(pos.reshape(-1, 3).astype("f4"), d.reshape(-1, 3).astype("f4"),
                              uv.reshape(-1, 2).astype("f4"), idx))
    return merge(parts)


def icosphere(subdivisions=4, radius=1.0):
    g = (1 + 5 ** .5) / 2
    v = np.array([(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g),
                  (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)], dtype=np.float64)
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    f = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
                  (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5),
                  (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)], dtype=np.int64)
    for _ in range(subdivisions):
        e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
        uniq, inv = np.unique(np.sort(e, axis=1), axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        mid = v[uniq[:, 0]] + v[uniq[:, 1]]
        mid /= np.linalg.norm(mid, axis=1, keepdims=True)
        base, n = len(v), len(f)
        v = np.concatenate([v, mid])
        ab, bc, ca = base + inv[:n], base + inv[n:2 * n], base + inv[2 * n:]
        a, b, c = f.T
        f = np.concatenate([np.stack(x, 1) for x in ((a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca))])
    uv = np.stack([np.arctan2(v[:, 0], v[:, 2]) / (2 * np.pi) + .5, np.arccos(np.clip(v[:, 1], -1, 1)) / np.pi], -1)
    return Mesh((v * radius).astype("f4"), v.astype("f4"), uv.astype("f4"), f.reshape(-1).astype("u4"))


def fibonacci_sphere(n):
    """(n,3) evenly spread unit directions."""
    i = np.arange(n) + 0.5
    phi = np.arccos(1 - 2 * i / n)
    th = np.pi * (1 + 5 ** .5) * i
    return np.stack([np.cos(th) * np.sin(phi), np.cos(phi), np.sin(th) * np.sin(phi)], -1).astype("f4")
