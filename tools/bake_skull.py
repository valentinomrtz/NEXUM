"""Sculpts the skull (and the serpent's head) as signed distance functions and bakes them to
vj_visuals/assets/skull*.npz. Only numpy is needed, and only here: the program just loads the result.

  python tools/bake_skull.py [skull|serpent] [--detail 0.8] [--out DIR]

Units are centimetres for the skull. Axes: +x left side, +y up, +z towards the face; y = 0 is the Frankfurt
plane (ear canal / lower orbit rim) and z = 0 the ear canal. Everything is modelled on x >= 0 and mirrored.
"""
import argparse
import time
from pathlib import Path

import numpy as np

ASSETS = Path(__file__).resolve().parent.parent / "vj_visuals" / "assets"

# --------------------------------------------------------------------------------------------- SDF kit
V = lambda *a: np.array(a, dtype=np.float32)


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def cut(a, hole, k):
    return smax(a, -hole, k)


def rotation(rx=0, ry=0, rz=0):
    """Degrees, applied x then y then z."""
    m = np.eye(3)
    for ax, deg in ((0, rx), (1, ry), (2, rz)):
        c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
        r = np.eye(3)
        i, j = (ax + 1) % 3, (ax + 2) % 3
        r[i, i], r[i, j], r[j, i], r[j, j] = c, -s, s, c
        m = r @ m
    return m.astype(np.float32)


def local(p, c, r=None):
    q = p - V(*c)
    return q if r is None else q @ r      # rows: q @ R == R^T q


def length(q):
    return np.sqrt(np.einsum("...i,...i", q, q))


def ellipsoid(p, c, r, rot=None):
    q = local(p, c, rot)
    r = V(*r)
    k0, k1 = length(q / r), length(q / (r * r))
    return np.where(k0 < 1e-4, -r.min(), k0 * (k0 - 1) / np.maximum(k1, 1e-6))


def cone(p, a, b, ra, rb, squash=None):
    """Capsule whose radius goes from ra to rb. `squash` scales space per axis (flattened cross sections)."""
    if squash is not None:
        s = V(*squash)
        return cone(p * s, V(*a) * s, V(*b) * s, ra, rb) / s.max()
    a, b = V(*a), V(*b)
    pa, ba = p - a, b - a
    h = np.clip(pa @ ba / (ba @ ba), 0, 1)
    return length(pa - h[..., None] * ba) - (ra + (rb - ra) * h)


def tube(p, pts, radii, n=14, squash=None):
    """Round tube along a Catmull-Rom spline."""
    c = np.column_stack([np.asarray(pts, float), radii])
    if squash is not None:
        c[:, :3] *= squash
        p = p * V(*squash)
    e = np.vstack([2 * c[0] - c[1], c, 2 * c[-1] - c[-2]])
    t = np.linspace(0, len(c) - 1 - 1e-6, n + 1)
    i, u = t.astype(int), (t % 1)[:, None]
    a, b, q, r = e[i], e[i + 1], e[i + 2], e[i + 3]
    c = 0.5 * (2 * b + (q - a) * u + (2 * a - 5 * b + 4 * q - r) * u ** 2 + (3 * b - a - 3 * q + r) * u ** 3)
    d = None
    for k in range(n):
        g = cone(p, c[k, :3], c[k + 1, :3], c[k, 3], c[k + 1, 3])
        d = g if d is None else np.minimum(d, g)
    return d / (max(squash) if squash is not None else 1)


def polygon(u, v, pts):
    """Signed distance to a 2D polygon."""
    pts = np.asarray(pts, np.float32)
    d, sgn = np.full(u.shape, 1e9, np.float32), np.ones(u.shape, np.float32)
    for i in range(len(pts)):
        (au, av), (bu, bv) = pts[i], pts[i - 1]
        eu, ev, wu, wv = bu - au, bv - av, u - au, v - av
        h = np.clip((wu * eu + wv * ev) / (eu * eu + ev * ev), 0, 1)
        d = np.minimum(d, (wu - eu * h) ** 2 + (wv - ev * h) ** 2)
        c1, c2, c3 = v >= av, v < bv, eu * wv > ev * wu
        sgn = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -sgn, sgn)
    return sgn * np.sqrt(d)


def slab(d2, w, half, r):
    """Extrude a 2D distance by +-half along w, edges rounded by r."""
    q = np.stack([d2 + r, np.abs(w) - half + r], -1)
    return length(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - r


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# --------------------------------------------------------------------------------------------- skull
def mirror(p, soft=0.0):
    q = p.copy()
    q[..., 0] = np.sqrt(p[..., 0] ** 2 + soft * soft) if soft else np.abs(p[..., 0])
    return q


ORBIT_C, ORBIT_R = (3.2, 1.7, 8.35), rotation(rx=-3, ry=17, rz=-10)


def orbit_shape(p, grow=0.0, depth=5.6):
    """Rounded-square cone that runs back and towards the midline."""
    q = local(p, ORBIT_C, ORBIT_R)
    t = np.clip(-q[..., 2] / depth, -0.5, 1)
    u = q[..., 0] + 0.85 * np.maximum(t, 0)
    v = q[..., 1] - 0.15 * np.maximum(t, 0)
    s = 1 - 0.66 * np.maximum(t, 0) ** 1.5 + 0.16 * np.maximum(-t, 0)
    a, b = 1.96 * s + grow, 1.66 * s + grow
    k = ((np.abs(u) / a) ** 2.6 + (np.abs(v) / b) ** 2.6) ** (1 / 2.6)
    return smax((k - 1) * np.minimum(a, b) * 0.9, -q[..., 2] - depth - grow, 0.6)


def cranium(p):
    m, s = mirror(p), mirror(p, 0.25)
    x, y, z = m[..., 0], m[..., 1], m[..., 2]

    # Vault: an egg that narrows towards the forehead, plus the masses that keep it from looking like a ball.
    e = p.copy()
    e[..., 0] *= 1 + 0.27 * smoothstep(-3.5, 8.5, z) + 0.05 * smoothstep(5, 0, y)
    d = ellipsoid(e, (0, 4.6, -0.15), (6.8, 7.0, 8.75)) * 0.9
    d = smin(d, ellipsoid(s, (2.6, 5.6, -3.0), (4.15, 4.6, 4.6)), 1.6)      # parietal eminence
    d = smin(d, ellipsoid(s, (1.2, 6.2, 4.6), (3.3, 3.5, 3.85)), 1.6)       # frontal eminence
    d = smin(d, ellipsoid(p, (0, 2.6, -4.9), (4.9, 3.9, 4.0)), 1.8)         # occipital
    d = smin(d, ellipsoid(s, (1.7, 0.2, -4.4), (3.2, 2.5, 3.2)), 1.8)       # cerebellar fossae
    d = smin(d, ellipsoid(p, (0, 1.0, -8.35), (1.1, 0.5, 0.5)), 1.2)        # external occipital protuberance
    d = smax(d, -(y + 2.3 - 0.04 * z), 1.4)                                 # flat base

    # Temporal fossa: pinches the skull behind the orbits, bounded by the temporal line.
    line = np.sqrt(((y - 1.8) / 6.0) ** 2 + ((z + 0.1) / 7.6) ** 2)
    d = d + 0.13 * smoothstep(1.06, 0.95, line) * smoothstep(2.5, 4.5, x)
    d = cut(d, ellipsoid(m, (8.05, 1.6, 4.9), (2.9, 4.8, 3.2), rotation(ry=14)), 1.8)

    # Brow: superciliary arches, glabella, zygomatic process of the frontal.
    d = smin(d, tube(s, [(0.5, 3.75, 8.45), (1.9, 4.2, 8.45), (3.5, 4.1, 8.05), (4.65, 3.4, 7.5), (5.1, 2.6, 7.1)],
                     [0.85, 0.78, 0.62, 0.5, 0.48]), 1.6)

    # Zygomatic: frontal process, body, buttress to the maxilla, arch back to the temple.
    zyg = tube(m, [(5.1, 2.7, 7.05), (4.98, 1.4, 6.9), (4.9, 0.3, 7.0), (4.5, -0.7, 7.15)], [0.48, 0.55, 0.78, 1.0])
    zyg = smin(zyg, ellipsoid(m, (4.35, -0.7, 7.25), (1.75, 1.25, 1.05), rotation(ry=38, rz=-10)), 0.9)
    zyg = smin(zyg, tube(m, [(4.4, -1.1, 7.3), (3.5, -2.0, 7.2), (3.0, -3.2, 7.0)], [0.9, 0.75, 0.55]), 0.8)
    arch = tube(m, [(5.0, -0.8, 6.9), (5.95, -0.62, 5.6), (6.45, -0.42, 4.1), (6.5, -0.15, 2.6), (6.05, 0.05, 1.0), (5.1, 0.35, -1.2)],
                [0.85, 0.62, 0.52, 0.5, 0.55, 0.5], squash=(1.9, 1, 1.0))
    zyg = smin(zyg, arch, 0.5)

    # Maxilla with alveolar process, frontal process beside the nose, nasal bones.
    mx = ellipsoid(p, (0, -1.7, 5.6), (3.35, 2.6, 3.2))
    mx = smin(mx, arch_band(m, UPPER, -3.25, 0.98, 0.40), 1.3)
    mx = smin(mx, tube(m, [(0.85, 3.2, 8.2), (1.2, 1.5, 8.6), (1.65, -0.6, 8.6), (1.9, -2.4, 8.35)], [0.5, 0.52, 0.6, 0.7]), 0.7)
    d = smin(d, mx, 0.8)
    d = smin(d, zyg, 0.9)
    d = smin(d, tube(m, [(1.5, 0.5, 8.5), (2.3, -0.25, 8.35), (3.4, -0.45, 8.05), (4.4, -0.2, 7.5)], [0.4, 0.5, 0.55, 0.5]), 0.7)
    d = smin(d, tube(s, [(0.2, 3.6, 8.55), (0.2, 2.6, 8.68), (0.2, 1.9, 8.98), (0.2, 1.2, 9.4)], [0.58, 0.52, 0.46, 0.34]), 0.7)

    d = cut(d, ellipsoid(m, (2.8, -1.3, 9.3), (0.95, 0.9, 0.8)), 0.9)       # canine fossa
    for tx, tz, w, top in ROOTS:                                            # root bulges over the teeth
        d = smin(d, cone(m, (tx, -4.0, tz), (tx * 0.94, top, tz - 0.3), w * 0.92, w * 0.5), 0.42)

    # Orbits: a closed bony socket, then the hole.
    shell = smax(orbit_shape(m, 0.42), local(m, ORBIT_C, ORBIT_R)[..., 2] + 0.55, 0.5)
    d = smin(d, shell, 0.5)
    d = cut(d, orbit_shape(m), 0.32)
    d = cut(d, cone(m, (2.7, 0.35, 7.0), (3.7, 0.1, 5.6), 0.1, 0.16), 0.1)       # inferior orbital fissure
    d = cut(d, cone(m, (2.45, -0.95, 7.7), (2.6, -1.1, 8.75), 0.12, 0.2), 0.12)   # infraorbital foramen
    d = cut(d, cone(m, (2.35, 3.35, 9.8), (2.3, 3.1, 8.4), 0.14, 0.14), 0.15)    # supraorbital notch

    # Nasal aperture (inverted heart), spine, septum and conchae.
    n = smin(ellipsoid(m, (0.55, -1.35, 8.4), (0.74, 0.8, 3.2)), ellipsoid(p, (0, -0.35, 8.4), (0.72, 1.3, 3.1)), 0.5)
    d = cut(d, n, 0.16)
    d = smin(d, cone(p, (0, -2.15, 8.2), (0, -2.0, 9.45), 0.36, 0.1), 0.25)
    d = np.minimum(d, slab(polygon(z, y, [(5, 2), (5, -2.1), (8.6, -2.1), (8.1, -1), (8.6, 0.5), (8.3, 2)]), x, 0.1, 0.06))
    d = np.minimum(d, cone(m, (1.25, -1.2, 8.0), (1.1, -1.35, 5.6), 0.3, 0.3))

    # Palate, behind the teeth.
    d = cut(d, ellipsoid(p, (0, -4.9, 5.9), (2.3, 2.0, 3.2)), 0.5)

    # Underside: pterygoid plates, mastoid, styloid, ear canal, foramen magnum, jaw socket.
    d = smin(d, tube(m, [(1.5, -1.2, 3.9), (1.6, -2.4, 4.0), (1.7, -3.4, 4.2)], [0.55, 0.45, 0.35], 4, squash=(1.6, 1, 0.8)), 0.4)
    d = smin(d, cone(m, (5.0, -0.6, -1.9), (4.95, -2.35, -1.15), 1.35, 0.72), 0.8)
    d = smin(d, cone(m, (4.3, -1.6, 0.3), (3.9, -3.9, 1.1), 0.26, 0.09), 0.25)
    d = cut(d, cone(m, (6.9, -0.35, 0.0), (4.6, -0.2, 0.2), 0.42, 0.3), 0.2)
    d = cut(d, ellipsoid(p, (0, -2.4, -2.6), (1.45, 1.6, 1.8)), 0.4)
    d = cut(d, ellipsoid(m, (5.0, -0.95, 1.35), (1.15, 0.75, 0.7)), 0.3)
    return d


# Dental arcades: half ellipse in the x/z plane then straight back. (half width, depth, z centre)
UPPER, LOWER = (2.95, 4.35, 4.85), (2.75, 4.15, 4.80)


def arch_point(arc, s):
    """Point and outward normal at arc length s from the midline."""
    a, b, zc = arc
    t = np.linspace(0, np.pi / 2, 400)
    x, z = a * np.sin(t), zc + b * np.cos(t)
    x, z = np.append(x, a + 0.12), np.append(z, zc - 3.0)
    ln = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(z)))])
    f = lambda q: V(np.interp(q, ln, x), np.interp(q, ln, z))
    c, tan = f(s), f(s + 0.03) - f(max(s - 0.03, 0))
    tan /= np.linalg.norm(tan)
    return c, V(-tan[1], tan[0])


def arch_band(m, arc, yc, hy, th):
    """Horseshoe wall that carries the teeth."""
    pts = [arch_point(arc, s)[0] for s in np.linspace(0, 7.0, 26)]
    d2 = None
    for a, b in zip(pts[:-1], pts[1:]):
        e = b - a
        wx, wz = m[..., 0] - a[0], m[..., 2] - a[1]
        h = np.clip((wx * e[0] + wz * e[1]) / (e @ e), 0, 1)
        q = np.hypot(wx - h * e[0], wz - h * e[1])
        d2 = q if d2 is None else np.minimum(d2, q)
    return slab(d2 - th - 0.14 * smoothstep(8.2, 6.0, m[..., 2]), m[..., 1] - yc, hy, 0.35)


# kind, mesial-distal width, crown height, depth at the neck
UPPER_TEETH = [("i", .86, 1.05, .62), ("i", .67, .92, .56), ("c", .77, 1.05, .74), ("p", .70, .82, .84), ("p", .68, .78, .84),
               ("m", 1.0, .74, 1.02), ("m", .95, .70, 1.0)]
LOWER_TEETH = [("i", .53, .90, .56), ("i", .58, .92, .58), ("c", .68, 1.04, .72), ("p", .70, .84, .74), ("p", .71, .80, .78),
               ("m", 1.10, .74, .98), ("m", 1.05, .70, .96)]


def tooth_layout(teeth, arc):
    """Teeth in contact along the arch, crowns meeting at the bite plane (upper incisors overlap the lower ones)."""
    s, out = 0.0, []
    for kind, w, h, dep in teeth:
        c, n = arch_point(arc, s + w / 2)
        neck = (-5.12 if kind in "ic" else -4.95) + h if arc is UPPER else -4.92 - h
        out.append((kind, w, h, dep, c, n, neck))
        s += w
    return out


ROOTS = [(c[0] + n[0] * 0.28, c[1] + n[1] * 0.28, 0.2 if k == "i" else 0.3 if k == "c" else 0.22, -1.3 if k == "c" else -2.2)
         for k, w, h, dep, c, n, _ in tooth_layout(UPPER_TEETH, UPPER)[:6]]
ROOTS_L = [(c[0] + n[0] * 0.22, c[1] + n[1] * 0.22, 0.16 if k == "i" else 0.25 if k == "c" else 0.2, -7.4 if k == "c" else -6.9)
           for k, w, h, dep, c, n, _ in tooth_layout(LOWER_TEETH, LOWER)[:6]]


def tooth(p, spec, up):
    """One crown. `up` is -1 for upper teeth (they point down)."""
    kind, w, h, dep, c, n, neck = spec
    qx, qz = p[..., 0] - c[0], p[..., 2] - c[1]
    u = qx * n[1] - qz * n[0]                          # along the arch
    r = qx * n[0] + qz * n[1]                          # outwards
    v = (p[..., 1] - neck) * up                        # 0 neck .. h edge
    t = np.clip(v / h, -0.8, 1.1)
    if kind == "i":
        hw = w * (0.36 + 0.14 * smoothstep(-0.1, 0.75, t))
        hd = dep * (0.5 - 0.36 * smoothstep(0.1, 1.05, t))
        r = r - 0.10 * np.sin(np.clip(t, 0, 1) * 2.6) + 0.35 * (u / w) ** 2
        top = h - 0.10 * (np.abs(u) / w * 2) ** 3
    elif kind == "c":
        hw = w * (0.37 + 0.13 * smoothstep(-0.1, 0.55, t) - 0.10 * smoothstep(0.6, 1.0, t))
        hd = dep * (0.5 - 0.30 * smoothstep(0.2, 1.05, t))
        r = r - 0.14 * np.sin(np.clip(t, 0, 1) * 2.8) + 0.6 * (u / w) ** 2
        top = h - 0.62 * np.abs(u + 0.04)
    else:
        hw = w * (0.39 + 0.11 * smoothstep(-0.1, 0.6, t))
        hd = dep * (0.44 + 0.06 * smoothstep(-0.1, 0.5, t) - 0.07 * smoothstep(0.6, 1.0, t))
        ku = 1.0 if kind == "p" else 2.0
        cusps = np.cos(np.pi * ku * u / w) if kind == "p" else np.abs(np.sin(np.pi * ku * u / w))
        top = h - 0.20 + 0.20 * np.maximum(cusps, 0) * np.abs(np.sin(np.pi * np.clip(r / dep, -.5, .5) * 1.05)) ** 0.7
        r = r + 0.25 * (u / w) ** 2
    q = np.stack([np.abs(u) - hw, np.abs(r) - hd], -1)
    rr = 0.16 if kind in "ic" else 0.24
    q2 = np.stack([q[..., 0] + rr, q[..., 1] + min(rr, dep * .14 + .06)], -1)
    side = length(np.maximum(q2, 0)) + np.minimum(q2.max(-1), 0) - rr
    return smax(smax(side, v - top, 0.12), -v - (0.5 if kind in "ic" else 0.25), 0.1)


def teeth(p, which):
    m = mirror(p)
    spec, up = (tooth_layout(UPPER_TEETH, UPPER), -1) if which == "upper" else (tooth_layout(LOWER_TEETH, LOWER), 1)
    d = None
    for t in spec:
        e = tooth(m, t, up)
        d = e if d is None else np.minimum(d, e)
    return d


def mandible(p):
    m, s = mirror(p), mirror(p, 0.3)
    x, y, z = m[..., 0], m[..., 1], m[..., 2]
    # Body: lower border and the wall above it (the border flares outwards to the angle), alveolar process.
    d = tube(s, [(0.0, -8.0, 8.45), (1.3, -8.05, 8.1), (2.6, -7.7, 6.8), (3.65, -7.1, 5.0), (4.35, -6.4, 3.3), (4.6, -5.9, 2.3)],
             [0.6, 0.6, 0.53, 0.5, 0.42, 0.3])
    d = smin(d, tube(s, [(0.0, -7.1, 8.35), (1.4, -7.1, 7.95), (2.6, -6.9, 6.5), (3.4, -6.3, 4.6), (4.2, -5.5, 3.0)],
                     [0.45, 0.48, 0.52, 0.55, 0.45]), 1.0)
    d = smin(d, arch_band(m, LOWER, -6.5, 0.68, 0.40), 0.9)
    d = smin(d, ellipsoid(p, (0, -7.95, 8.85), (0.95, 0.7, 0.5)), 0.8)               # mental protuberance
    d = smin(d, ellipsoid(m, (1.2, -8.3, 8.45), (0.65, 0.4, 0.5)), 0.6)
    d = cut(d, ellipsoid(p, (0, -6.85, 9.75), (1.6, 0.5, 0.6)), 0.8)
    for tx, tz, w, bot in ROOTS_L:
        d = smin(d, cone(m, (tx, -5.9, tz), (tx, bot, tz - 0.12), w * 0.85, w * 0.4), 0.42)
    # Ramus: a plate with the angle, the condyle neck, the notch and the coronoid process.
    ram = [(0.75, -3.0), (0.95, -1.5), (0.85, -0.75), (1.75, -0.75), (2.0, -1.45), (2.5, -1.95), (3.1, -1.9), (3.6, -1.3), (4.0, -0.4), (4.3, -0.35),
           (4.45, -1.6), (4.6, -3.2), (4.85, -4.4), (5.3, -5.3), (4.6, -6.3), (3.2, -6.7), (2.1, -6.5), (1.2, -5.7), (0.75, -4.6)]
    bend = x - (4.75 + 0.07 * (y + 3.0) + 0.22 * smoothstep(-4.4, -6.2, y) - 0.1 * (z - 3.0 + np.sqrt((z - 3.0) ** 2 + 1.0)))
    d = smin(d, slab(polygon(z, y, ram), bend, 0.25, 0.22), 1.0)
    d = smin(d, tube(m, [(3.6, -5.5, 5.2), (4.25, -4.3, 4.5), (4.6, -2.4, 4.2)], [0.36, 0.3, 0.2], 6), 0.6)         # oblique line
    d = smin(d, cone(m, (4.3, -0.62, 1.25), (5.5, -0.62, 1.35), 0.4, 0.42), 0.35)                                   # condyle
    d = cut(d, cone(m, (2.55, -7.0, 8.2), (2.3, -6.95, 6.9), 0.15, 0.15), 0.12)                                     # mental foramen
    return d


# --------------------------------------------------------------------------------------------- meshing
def spaced(lo, hi, h, focus=(), start=None):
    """Grid coordinates with step h, refined around `focus` = [(centre, half width, step)]."""
    out, x = [start if start is not None else lo], start if start is not None else lo
    while x < hi:
        step = h
        for c, w, f in focus:
            step = min(step, f + (h - f) * smoothstep(w, w * 1.0 + 12 * h, abs(x - c)))
        x += float(step)
        out.append(x)
    return np.array(out, np.float32)


def eval_grid(f, gx, gy, gz):
    out = np.empty((len(gx), len(gy), len(gz)), np.float32)
    yz = np.stack(np.meshgrid(gy, gz, indexing="ij"), -1)
    n = max(1, 400_000 // yz[..., 0].size)
    for i in range(0, len(gx), n):
        xs = gx[i:i + n]
        p = np.empty((len(xs), *yz.shape[:2], 3), np.float32)
        p[..., 0], p[..., 1:] = xs[:, None, None], yz
        out[i:i + n] = f(p)
    return out


def gradient(f, p, e=0.01):
    g = np.empty_like(p)
    for k in range(3):
        d = np.zeros(3, np.float32)
        d[k] = e
        g[:, k] = f(p + d) - f(p - d)
    return g / (2 * e)


def surface_nets(F, gx, gy, gz):
    """Dual contouring without sharp features: one vertex per cell that the surface crosses."""
    S = F < 0
    c = S[:-1, :-1, :-1].astype(np.uint8)
    corners = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    n = [a - 1 for a in F.shape]
    total = sum(S[i:i + n[0], j:j + n[1], k:k + n[2]].astype(np.uint8) for i, j, k in corners)
    idx = np.argwhere((total > 0) & (total < 8))
    ids = np.full(c.shape, -1, np.int32)
    ids[tuple(idx.T)] = np.arange(len(idx))
    val = np.stack([F[idx[:, 0] + i, idx[:, 1] + j, idx[:, 2] + k] for i, j, k in corners], 1)
    acc, cnt = np.zeros((len(idx), 3)), np.zeros(len(idx))
    C = np.array(corners, float)
    for a in range(8):
        for b in range(a + 1, 8):
            if np.abs(C[a] - C[b]).sum() != 1:
                continue
            va, vb = val[:, a], val[:, b]
            hit = (va < 0) != (vb < 0)
            t = va[hit] / (va[hit] - vb[hit])
            acc[hit] += C[a] + t[:, None] * (C[b] - C[a])
            cnt[hit] += 1
    f = acc / cnt[:, None]
    pos = np.stack([g[idx[:, k]] + f[:, k] * (g[idx[:, k] + 1] - g[idx[:, k]]) for k, g in enumerate((gx, gy, gz))], 1)
    quads = []
    for ax in range(3):
        o1, o2 = np.eye(3, dtype=int)[(ax + 1) % 3], np.eye(3, dtype=int)[(ax + 2) % 3]
        a = S[tuple(slice(0, -1) if k == ax else slice(1, -1) for k in range(3))]
        b = S[tuple(slice(1, None) if k == ax else slice(1, -1) for k in range(3))]
        e = np.argwhere(a != b)
        if not len(e):
            continue
        inside = a[tuple(e.T)]
        cell = e + 1
        cell[:, ax] -= 1
        q = np.stack([ids[tuple((cell - o1 - o2).T)], ids[tuple((cell - o2).T)], ids[tuple(cell.T)], ids[tuple((cell - o1).T)]], 1)
        quads.append(np.where(inside[:, None], q, q[:, ::-1]))
    q = np.concatenate(quads)
    q = q[(q >= 0).all(1)]
    # split along the shorter diagonal
    d1 = np.linalg.norm(pos[q[:, 0]] - pos[q[:, 2]], axis=1)
    d2 = np.linalg.norm(pos[q[:, 1]] - pos[q[:, 3]], axis=1)
    tri = np.where((d1 <= d2)[:, None], q[:, [0, 1, 2, 0, 2, 3]], q[:, [1, 2, 3, 1, 3, 0]])
    return pos.astype(np.float32), tri.reshape(-1, 3)


def mesh_sdf(f, gx, gy, gz, seam=True):
    F = eval_grid(f, gx, gy, gz)
    p, tri = surface_nets(F, gx, gy, gz)
    on_seam = (np.abs(p[:, 0]) < 1e-4) if seam else np.zeros(len(p), bool)
    for _ in range(3):                                   # pull vertices onto the true surface
        g = gradient(f, p)
        p -= (f(p) / np.maximum(np.einsum("ij,ij->i", g, g), 0.2))[:, None] * g * 0.9
        p[on_seam, 0] = 0
    n = gradient(f, p, 0.02)
    n[on_seam, 0] = 0
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    return p, n, tri


def smooth(a, tri, rounds):
    """Laplacian smoothing of per-vertex values."""
    f = tri.reshape(-1, 3)
    i, j = f.reshape(-1), f[:, [1, 2, 0]].reshape(-1)
    cnt = np.bincount(i, minlength=len(a)) + 1e-9
    for _ in range(rounds):
        a = 0.5 * a + 0.5 * np.stack([np.bincount(i, a[:, k][j], minlength=len(a)) / cnt for k in range(a.shape[1])], 1)
    return a


class Field:
    """Trilinear lookup of a baked grid, mirrored in x."""

    def __init__(self, f, lo, hi, h):
        self.lo = V(*lo)
        self.h = h
        ax = [np.arange(l, u + h, h, dtype=np.float32) for l, u in zip(lo, hi)]
        self.F = eval_grid(f, *ax)

    def __call__(self, p):
        q = p.copy()
        q[..., 0] = np.abs(q[..., 0])
        q = (q - self.lo) / self.h
        i = np.clip(np.floor(q).astype(np.int32), 0, np.array(self.F.shape) - 2)
        t = np.clip(q - i, 0, 1)
        F, (a, b, c), (u, v, w) = self.F, np.moveaxis(i, -1, 0), np.moveaxis(t, -1, 0)
        g = lambda x: (F[a + x, b, c] * (1 - v) + F[a + x, b + 1, c] * v) * (1 - w) + (F[a + x, b, c + 1] * (1 - v) + F[a + x, b + 1, c + 1] * v) * w
        return g(0) * (1 - u) + g(1) * u


def bake_ao(field, p, n, rays=64, reach=7.0):
    """Cosine-weighted hemisphere visibility, sphere traced through the grid."""
    k = np.arange(rays) + 0.5
    r, a = np.sqrt(k / rays), k * 2.399963
    d = np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - k / rays)], -1)
    t1 = np.cross(n, np.where(np.abs(n[:, 1:2]) < 0.9, V(0, 1, 0), V(1, 0, 0)))
    t1 /= np.linalg.norm(t1, axis=1, keepdims=True)
    t2 = np.cross(n, t1)
    ao = np.zeros(len(p), np.float32)
    for dx, dy, dz in d:
        w = (t1 * dx + t2 * dy + n * dz).astype(np.float32)
        t, vis = np.full(len(p), field.h * 1.6, np.float32), np.ones(len(p), np.float32)
        for _ in range(16):
            s = field(p + n * field.h * 0.5 + w * t[:, None])
            vis = np.minimum(vis, np.clip(0.5 + 8 * s / (t + .3), 0, 1))
            t = np.minimum(t + np.clip(s, field.h * .8, 3.0), reach)
        ao += np.where(t >= reach, np.maximum(vis, 0.0), vis * 0.25)
    return ao / rays


# --------------------------------------------------------------------------------------------- packing
def pack(path, parts, center, scale, ids=None):
    """parts: list of (positions, normals, triangles, ao, cavity). Half meshes, quantised to 16/8 bits."""
    pos, nor, tri, shade, part, base = [], [], [], [], [], 0
    ids = range(len(parts)) if ids is None else ids
    for i, (p, n, t, ao, cav) in enumerate(parts):
        pos.append((p - V(*center)) * scale)
        nor.append(n)
        tri.append(t + base)
        shade.append(np.stack([ao, cav], 1))
        part.append(np.broadcast_to(np.uint8(ids[i]), len(p)))
        base += len(p)
    p, n, t, s = np.concatenate(pos), np.concatenate(nor), np.concatenate(tri), np.concatenate(shade)
    lo, hi = p.min(0), p.max(0)
    # delta-coded planes compress about twice as well
    q = np.round((p - lo) / (hi - lo) * 65535).astype(np.int32)
    delta = lambda a: np.diff(a, axis=0, prepend=0).T
    np.savez_compressed(path, lo=lo, hi=hi, pos=delta(q).astype(np.uint16), nor=np.round(n * 127).astype(np.int8).T,
                        tri=delta(t.astype(np.int32)), shade=np.round(np.clip(s, 0, 1) * 255).astype(np.uint8).T,
                        part=np.concatenate(part))
    print(f"{path}: {len(p) * 2} vertices, {len(t) * 2} triangles, {path.stat().st_size / 1e6:.2f} MB")


def bake_skull(out, detail):
    t0 = time.time()
    h = 0.17 / detail
    face = 0.115 / detail
    f = lambda q: np.minimum(np.minimum(cranium(q), mandible(q)), np.minimum(teeth(q, "upper"), teeth(q, "lower")))
    field = Field(f, (0, -10, -10.5), (8.2, 13, 12), 0.12)
    print(f"  field {time.time() - t0:.0f}s")

    def finish(fn, *g, seam=True):
        p, n, t = mesh_sdf(fn, *g, seam=seam)
        ao = bake_ao(field, p, n)
        cav = np.clip(0.5 + (field(p + n * 0.35) - 0.35) * 1.6 - (field(p - n * 0.35) + 0.35) * 1.6, 0, 1)
        print(f"  {len(t) * 2} tris {time.time() - t0:.0f}s")
        ao, cav = smooth(np.stack([ao, cav], 1), t, 5).T
        if seam:                                          # bone: melt the facets left by the polynomial blends
            n = smooth(n, t, 3)
            n[np.abs(p[:, 0]) < 1e-4, 0] = 0
            n /= np.linalg.norm(n, axis=1, keepdims=True)
        return p, n, t, ao, cav

    gx = spaced(0, 7.6, h, [(2.5, 2.9, face)], start=-face / 2)
    parts = [finish(cranium, gx, spaced(-5, 12.6, h, [(0, 4.2, face)]), spaced(-10.2, 11.2, h, [(8.4, 2.4, face)])),
             finish(mandible, spaced(0, 6.8, face * 1.25, start=-face * 1.25 / 2), spaced(-9.4, 0.6, face * 1.25), spaced(-0.2, 10.4, face * 1.25))]
    ht = 0.07 / detail
    for spec, arc, up in ((UPPER_TEETH, UPPER, -1), (LOWER_TEETH, LOWER, 1)):
        for t in tooth_layout(spec, arc):
            c, neck, r = t[4], t[6], 0.95
            ylo, yhi = sorted((neck - up * 0.75, neck + up * (t[2] + 0.15)))
            k = 1.0 if t[0] in "ic" else 1.25
            parts.append(finish(lambda q, t=t: tooth(q, t, up), np.arange(c[0] - r, c[0] + r, ht * k, np.float32),
                                       np.arange(ylo, yhi, ht * k, np.float32), np.arange(c[1] - r, c[1] + r, ht * k, np.float32), seam=False))
    # part ids: 0 cranium, 1 mandible, 2.. upper teeth, 10.. lower teeth
    ids = [0, 1, *range(2, 2 + len(UPPER_TEETH)), *range(10, 10 + len(LOWER_TEETH))]
    pack(out / "skull.npz", parts, center=(0, 1.6, 0.8), scale=0.1, ids=ids)


# --------------------------------------------------------------------------------------------- serpent head
# Own units: the neck (radius 2) ends at z = 0, the snout reaches z = 9.4. +y up.
def dragon_upper(p):
    m, s = mirror(p), mirror(p, 0.2)
    x, y, z = m[..., 0], m[..., 1], m[..., 2]
    d = ellipsoid(p, (0, 0.75, 1.9), (2.15, 1.65, 3.1))
    d = smin(d, tube(s, [(0.25, 0.75, 2.5), (0.3, 0.75, 4.6), (0.35, 0.6, 6.6), (0.35, 0.35, 8.3)], [1.6, 1.15, 0.88, 0.78]), 0.9)
    d = smin(d, cone(p, (0, 0, -2.5), (0, 0.1, 1.2), 2.0, 2.0), 1.2)                                     # neck
    d = smin(d, ellipsoid(m, (1.75, -0.1, 1.7), (0.85, 1.15, 1.7), rotation(rx=-12)), 0.7)                # cheek muscle
    d = cut(d, ellipsoid(m, (1.75, 0.85, 5.3), (0.55, 0.5, 1.5), rotation(ry=-14)), 0.6)                  # hollow before the eye
    # Brow: a heavy ridge that sweeps back into a spike.
    d = smin(d, tube(m, [(0.62, 1.35, 6.5), (1.15, 1.7, 5.2), (1.7, 1.85, 3.9), (2.15, 1.85, 2.5), (2.6, 2.15, 1.1), (2.95, 2.6, 0.0)],
                     [0.22, 0.42, 0.5, 0.45, 0.3, 0.05]), 0.35)
    d = smin(d, tube(m, [(1.5, 0.35, 5.1), (1.95, 0.25, 4.0), (2.2, 0.5, 2.7), (2.5, 0.6, 1.2)], [0.22, 0.32, 0.36, 0.1]), 0.3)     # cheekbone
    d = cut(d, ellipsoid(m, (1.85, 1.05, 4.05), (0.75, 0.56, 0.95), rotation(ry=-12, rx=8)), 0.2)         # eye socket
    d = smin(d, ellipsoid(m, (0.55, 0.95, 8.35), (0.42, 0.38, 0.7), rotation(rx=20)), 0.35)              # nostrils
    d = cut(d, tube(m, [(0.95, 1.1, 8.75), (0.7, 0.95, 8.4), (0.5, 0.8, 7.9)], [0.2, 0.2, 0.1], 5), 0.12)
    d = smin(d, tube(s, [(0.12, 1.25, 8.2), (0.12, 1.5, 6.5), (0.12, 1.85, 4.4), (0.12, 2.35, 2.2), (0.12, 2.1, -0.5)], [0.2, 0.22, 0.26, 0.3, 0.2]), 0.5)
    lip = -0.42 + 0.35 * np.sin(np.clip((z - 2.0) / 6.8, 0, 1) * np.pi * 1.5) - 0.55 * smoothstep(7.4, 9.2, z)
    d = smax(d, (lip - y) * 0.9 * smoothstep(-0.6, 1.4, z) - 9 * smoothstep(1.4, -0.6, z), 0.25)         # mouth line, hooked beak
    d = smin(d, tube(m, [(0.45, -0.55, 9.0), (1.0, -0.4, 7.9), (1.22, -0.5, 6.4), (1.5, -0.32, 4.7), (1.85, -0.2, 3.2), (2.15, -0.2, 1.9)],
                     [0.24, 0.26, 0.26, 0.26, 0.26, 0.2], 16), 0.25)                                     # upper lip
    return cut(d, ellipsoid(p, (0, -0.8, 5.4), (0.85, 0.75, 3.2)), 0.3)                                    # palate


def dragon_lower(p):
    m, s = mirror(p), mirror(p, 0.2)
    d = tube(s, [(0.5, -0.95, 1.2), (0.55, -1.3, 3.2), (0.45, -1.35, 5.4), (0.3, -1.25, 7.4), (0.2, -1.15, 8.5)], [0.95, 0.85, 0.72, 0.62, 0.5])
    d = smin(d, ellipsoid(m, (1.55, -0.75, 1.5), (0.7, 0.8, 1.6)), 0.6)
    d = smax(d, m[..., 1] + 0.72 - 0.10 * np.sin(m[..., 2] * 0.9), 0.2)
    d = smin(d, tube(m, [(0.35, -0.85, 8.75), (0.85, -0.8, 7.6), (1.12, -0.85, 5.8), (1.42, -0.75, 3.8), (1.75, -0.6, 2.2)],
                     [0.26, 0.25, 0.25, 0.26, 0.3]), 0.25)
    d = cut(d, ellipsoid(p, (0, -0.55, 5.2), (0.92, 0.75, 3.2)), 0.25)
    d = smin(d, cone(p, (0, -1.4, 7.9), (0, -2.3, 7.5), 0.35, 0.05), 0.3)                                  # chin spike
    return smin(d, tube(m, [(1.6, -1.2, 2.6), (2.1, -1.7, 1.4), (2.5, -2.1, 0.0)], [0.4, 0.28, 0.04], 8), 0.3)


def ringed(p, pts, radii, rings, depth, n=16):
    """Horn: a tapering curve with growth rings."""
    d = tube(p, pts, radii, n)
    a, b = V(*pts[0]), V(*pts[-1])
    h = (p - a) @ (b - a) / ((b - a) @ (b - a))
    return d + depth * (0.5 + 0.5 * np.cos(h * rings * 2 * np.pi)) ** 3 * smoothstep(0.9, 0.5, h)


def fangs(m, lip, down, big):
    d = None
    for i, (x, y, z) in enumerate(lip):
        ln = big[i]
        e = tube(m, [(x, y, z), (x + 0.05, y + down * ln * 0.55, z + 0.02), (x - 0.02, y + down * ln, z - 0.22 * ln)],
                 [0.10 + 0.10 * ln, 0.07 + 0.07 * ln, 0.012], 5)
        d = e if d is None else np.minimum(d, e)
    return d


def dragon_horns(p):
    m = mirror(p)
    d = ringed(m, [(1.05, 1.9, 1.5), (1.65, 3.4, 0.3), (2.5, 4.5, -2.0), (3.0, 4.9, -4.8), (2.8, 5.9, -7.6)], [0.78, 0.68, 0.5, 0.3, 0.04], 14, 0.10, 24)
    d = np.minimum(d, ringed(m, [(1.95, 1.0, 1.0), (2.8, 1.2, -0.4), (3.4, 1.05, -2.2), (3.6, 1.35, -3.9)], [0.4, 0.33, 0.2, 0.03], 8, 0.06))
    d = np.minimum(d, ringed(m, [(2.0, -0.1, 0.9), (2.7, -0.35, -0.4), (3.1, -0.65, -2.0)], [0.32, 0.22, 0.03], 5, 0.05, 10))
    for z, h, y in ((7.0, 0.6, 1.45), (5.8, 0.8, 1.75), (4.5, 1.0, 2.15), (3.0, 1.3, 2.6), (1.4, 1.6, 2.55), (-0.3, 1.8, 2.2)):   # crest
        d = np.minimum(d, tube(m, [(0, y - 0.2, z), (0, y + h * 0.55, z - h * 0.45), (0, y + h, z - h * 1.35)], [0.32, 0.22, 0.03], 5, squash=(1.4, 1, 1)))
    lip = [(0.42, -0.62, 9.0), (0.8, -0.55, 8.35), (1.02, -0.5, 7.6), (1.1, -0.55, 6.9), (1.2, -0.6, 6.2), (1.3, -0.55, 5.5), (1.42, -0.45, 4.8), (1.55, -0.38, 4.1)]
    return np.minimum(d, fangs(m, lip, -1, [0.6, 1.25, 0.6, 0.8, 0.95, 0.7, 0.6, 0.45]))


def dragon_teeth(p):
    lip = [(0.3, -0.8, 8.65), (0.62, -0.75, 8.0), (0.86, -0.78, 7.2), (0.98, -0.8, 6.5), (1.08, -0.8, 5.8), (1.2, -0.75, 5.1), (1.32, -0.7, 4.4)]
    return fangs(mirror(p), lip, 1, [0.5, 1.05, 0.7, 0.5, 0.6, 0.5, 0.4])


def dragon_tongue(p):
    m = mirror(p, 0.08)
    return tube(m, [(0.1, -1.1, 2.5), (0.12, -1.0, 4.6), (0.12, -0.8, 6.2), (0.15, -0.72, 7.4), (0.3, -0.85, 8.3), (0.42, -0.72, 9.0)],
                [0.3, 0.32, 0.26, 0.2, 0.14, 0.06], 16, squash=(0.6, 1.2, 1))


def bake_serpent(out, detail):
    h = 0.115 / detail
    skins = [dragon_upper, dragon_lower]
    field = Field(lambda q: np.minimum(np.minimum(dragon_upper(q), dragon_lower(q)), dragon_horns(q)), (0, -4, -8), (5, 7, 11.5), 0.14)
    parts = []
    for f, k, lo, hi in ((dragon_upper, 1, (3.6, -2.4, -2.2), (0, 3.2, 10)), (dragon_lower, 1, (3.0, -2.8, -0.6), (0, 0.4, 9.6)),
                         (dragon_horns, .8, (4.2, -2.6, -8.2), (0, 6.6, 9.6)), (dragon_teeth, .55, (1.8, -1.2, 4), (0, .6, 9.2)),
                         (dragon_tongue, .8, (1.2, -1.6, 2), (0, .3, 10.6))):
        st = h * k
        p, n, t = mesh_sdf(f, np.arange(-st / 2, lo[0], st, np.float32), np.arange(lo[1], hi[1], st, np.float32), np.arange(lo[2], hi[2], st, np.float32))
        ao = bake_ao(field, p, n, 48, 5.0)
        cav = np.clip(0.5 + (field(p + n * 0.3) - 0.3) * 1.8 - (field(p - n * 0.3) + 0.3) * 1.8, 0, 1)
        parts.append((p, n, t, *smooth(np.stack([ao, cav], 1), t, 4 if f in skins else 1).T))
    # part ids: 0 skull, 1 lower jaw, 2 horns and fangs, 3 lower teeth, 5 tongue (odd ids move with the jaw)
    pack(out / "skull_serpent.npz", parts, center=(0, 0, 0), scale=0.1, ids=[0, 1, 2, 3, 5])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="?", default="all", choices=("all", "skull", "serpent"))
    ap.add_argument("--detail", type=float, default=0.8)
    ap.add_argument("--out", type=Path, default=ASSETS)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.what in ("all", "skull"):
        bake_skull(a.out, a.detail)
    if a.what in ("all", "serpent"):
        bake_serpent(a.out, a.detail)


if __name__ == "__main__":
    main()
