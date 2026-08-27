"""A real, tiny 3D geometry kit: icosphere generation, used by the
ferrofluid visual mode to render an actual displaced 3D mesh (vertices,
triangles, per-face normals, perspective projection) — not a 2D shading
trick. Rasterized in software (numpy for the vector math, pygame's
polygon fill for the actual pixels) so it needs no OpenGL/GPU dependency.
"""
import numpy as np

_ICOSAHEDRON_VERTS = [
    (-1, 1.618033988749895, 0), (1, 1.618033988749895, 0),
    (-1, -1.618033988749895, 0), (1, -1.618033988749895, 0),
    (0, -1, 1.618033988749895), (0, 1, 1.618033988749895),
    (0, -1, -1.618033988749895), (0, 1, -1.618033988749895),
    (1.618033988749895, 0, -1), (1.618033988749895, 0, 1),
    (-1.618033988749895, 0, -1), (-1.618033988749895, 0, 1),
]

_ICOSAHEDRON_FACES = [
    (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
    (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
    (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
    (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
]


def build_icosphere(subdivisions):
    """Returns (verts, faces): verts is (V,3) float32 unit-length vectors,
    faces is (F,3) int32 vertex indices. Standard subdivide-and-normalize
    icosphere — subdivisions=0 gives the base 12-vertex/20-face icosahedron."""
    verts = [np.array(v, dtype=np.float64) for v in _ICOSAHEDRON_VERTS]
    for i, v in enumerate(verts):
        verts[i] = v / np.linalg.norm(v)
    faces = [tuple(f) for f in _ICOSAHEDRON_FACES]

    midpoint_cache = {}

    def midpoint(i1, i2):
        key = (i1, i2) if i1 < i2 else (i2, i1)
        cached = midpoint_cache.get(key)
        if cached is not None:
            return cached
        mid = (verts[i1] + verts[i2]) / 2.0
        mid = mid / np.linalg.norm(mid)
        verts.append(mid)
        idx = len(verts) - 1
        midpoint_cache[key] = idx
        return idx

    for _ in range(subdivisions):
        new_faces = []
        for a, b, c in faces:
            ab, bc, ca = midpoint(a, b), midpoint(b, c), midpoint(c, a)
            new_faces += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = new_faces

    return np.array(verts, dtype=np.float32), np.array(faces, dtype=np.int32)
