"""Pygame renderer with ten audio-reactive visual modes, plus a crossfade
transition whenever the active mode changes.

bars/radial/particles are simple shape-mapping visualizers; kaleidoscope,
halftone, thermal, ferrofluid, metaballs and mosaic are inspired by the
actual tool categories of a reference VJ/motion-graphics site (kaleidoscope
grid/mirror controls, a "Halftone" tool, "Ferrofluid"/"Ferrofluid Spikes"
tools, a "Metaball" ("Molecules") tool, a "Thermal" tool, and "Pixelator"/
"Brutalist" blocky tools) reimplemented from scratch here as real-time,
pure-pygame/numpy renderers rather than the WebGL shaders that site uses.
"ferrofluid" is an actual 3D model — a displaced icosphere mesh, rotated,
projected with perspective, and rasterized with real per-face lighting —
not a 2D image; see mesh3d.py. "sand" is a real Chladni-plate cymatics
simulation: thousands of sand-grain particles physically migrate away
from a vibrating plate's antinodes toward its nodal lines, whose shape is
driven by the music, not a decorative pattern.
"""
import colorsys
import math
import random

import numpy as np
import pygame
import pygame.surfarray

from .mesh3d import build_icosphere
from .settings import VisualSettings

MODES = (
    "bars", "radial", "particles",
    "kaleidoscope", "halftone", "thermal", "ferrofluid", "metaballs", "mosaic",
    "sand",
)

# Modes that paint the whole frame themselves each call (a field/image, not
# incremental shapes) — they skip the shared dark trail background.
_FULL_REDRAW_MODES = ("thermal", "metaballs", "ferrofluid", "sand")

TRANSITION_FRAMES = 26  # ~0.2-0.3s of real time at 90-120fps


def _hsv_color(hue_deg, s, v):
    s = min(1.0, max(0.0, s))
    v = min(1.0, max(0.0, v))
    r, g, b = colorsys.hsv_to_rgb((hue_deg % 360) / 360.0, s, v)
    return int(r * 255), int(g * 255), int(b * 255)


def _thermal_rgb(t):
    """Vectorized black -> purple -> red -> orange -> white heat ramp. t: ndarray in 0..1."""
    stops_t = (0.0, 0.25, 0.5, 0.75, 1.0)
    stops_r = (5, 60, 180, 255, 255)
    stops_g = (5, 10, 20, 120, 240)
    stops_b = (20, 110, 60, 20, 180)
    r = np.interp(t, stops_t, stops_r)
    g = np.interp(t, stops_t, stops_g)
    b = np.interp(t, stops_t, stops_b)
    return np.stack([r, g, b], axis=-1).astype(np.uint8)


class Particle:
    __slots__ = ("x", "y", "r", "vx", "vy")

    def __init__(self):
        self.x = random.random()
        self.y = random.random()
        self.r = 1 + random.random() * 2
        self.vx = (random.random() - 0.5) * 0.0009
        self.vy = (random.random() - 0.5) * 0.0009


class VisualRenderer:
    def __init__(self, screen, settings=None, mode="bars", n_particles=140):
        self.screen = screen
        self.settings = settings or VisualSettings()
        self.mode = mode
        self._last_mode = mode
        self.hue = 200.0
        self.particles = [Particle() for _ in range(n_particles)]
        self._fade = None
        self._draw_surface = None
        self._time = 0.0

        self._transition_active = False
        self._transition_from = None
        self._transition_frame = 0

        self._kaleido_seed = None
        self._thermal_hist = None
        self._mb_field_shape = None
        self._mb_xx = None
        self._mb_yy = None

        self._ff_mesh_ready = False
        self._ff_verts = self._ff_faces = None
        self._ff_face_a = self._ff_face_b = self._ff_face_c = None
        self._ff_spike_axes = None
        self._ff_face_noise = None
        self._ff_rot = 0.0

        self._sand_pos = None
        self._sand_rng = None
        self._sand_weights = None

        self._build_fade_surface()

    def resize(self, w, h):
        self.screen = pygame.display.get_surface()
        self._build_fade_surface()
        self._draw_surface = None  # lazily rebuilt at the new size
        self._transition_active = False

    def _build_fade_surface(self):
        w, h = self.screen.get_size()
        self._fade = pygame.Surface((w, h))
        self._fade.fill((6, 6, 12))

    def render(self, frame):
        w, h = self.screen.get_size()
        if w == 0 or h == 0:
            return

        self._time += 0.016
        hue_speed = self.settings.hue_speed
        self.hue = (
            self.hue + (0.15 + frame["bass"] * 0.6 + (12 if frame["beat"] else 0)) * hue_speed
        ) % 360

        if self.mode != self._last_mode:
            # Snapshot whatever's currently on screen so the new mode can
            # crossfade in over it instead of hard-cutting.
            self._transition_from = self.screen.copy()
            self._transition_frame = 0
            self._transition_active = True
            self._last_mode = self.mode

        if self._draw_surface is None or self._draw_surface.get_size() != (w, h):
            self._draw_surface = pygame.Surface((w, h))

        target = self._draw_surface
        if self.mode not in _FULL_REDRAW_MODES:
            self._fade.set_alpha(140 if frame["beat"] else 56)
            target.blit(self._fade, (0, 0))

        draw = self._DRAWERS.get(self.mode, VisualRenderer._draw_bars)
        draw(self, target, frame, w, h)

        if self._transition_active:
            progress = min(1.0, self._transition_frame / TRANSITION_FRAMES)
            self._transition_frame += 1
            self.screen.blit(self._transition_from, (0, 0))
            target.set_alpha(int(255 * progress))
            self.screen.blit(target, (0, 0))
            target.set_alpha(255)
            if progress >= 1.0:
                self._transition_active = False
                self._transition_from = None
        else:
            self.screen.blit(target, (0, 0))

        if frame["beat"]:
            flash = pygame.Surface((w, h))
            flash.fill((255, 255, 255))
            flash.set_alpha(15)
            self.screen.blit(flash, (0, 0))

    # -- simple shape-mapping modes -----------------------------------

    def _draw_bars(self, target, frame, w, h):
        spectrum = frame.get("spectrum")
        if spectrum is None or len(spectrum) == 0:
            return
        sat = self.settings.saturation
        bri = self.settings.brightness
        bars = 64
        step = max(1, len(spectrum) // bars)
        bw = w / bars
        for i in range(bars):
            v = float(spectrum[min(i * step, len(spectrum) - 1)])
            bar_h = v * h * 0.85 * (1 + frame["bass"] * 0.3)
            hue = self.hue + i * (360 / bars) * 0.4
            color = _hsv_color(hue, sat, bri + v * 0.2)
            pygame.draw.rect(
                target, color,
                (int(i * bw + 1), int(h - bar_h), max(1, int(bw - 2)), int(bar_h)),
            )

    def _draw_radial(self, target, frame, w, h):
        sat = self.settings.saturation
        bri = self.settings.brightness
        cx, cy = w / 2, h / 2
        base_r = min(w, h) * (0.12 + frame["bass"] * 0.12)

        for ring, energy in enumerate((frame["bass"], frame["mid"], frame["treble"])):
            radius = base_r + ring * base_r * 0.9 + energy * min(w, h) * 0.28
            hue = self.hue + ring * 60
            color = _hsv_color(hue, sat, bri + 0.05)
            width = max(1, int(2 + energy * 10))
            pygame.draw.circle(target, color, (int(cx), int(cy)), max(1, int(radius)), width)

        if frame["beat"]:
            pygame.draw.circle(
                target, (255, 255, 255), (int(cx), int(cy)), max(1, int(base_r * 1.6)), 4
            )

    def _draw_particles(self, target, frame, w, h):
        sat = self.settings.saturation
        bri = self.settings.brightness
        speed_mul = (1 + frame["level"] * 6 + (4 if frame["beat"] else 0)) * self.settings.motion_speed
        for p in self.particles:
            p.x += p.vx * speed_mul
            p.y += p.vy * speed_mul
            if p.x < 0 or p.x > 1:
                p.vx *= -1
                p.x = min(1, max(0, p.x))
            if p.y < 0 or p.y > 1:
                p.vy *= -1
                p.y = min(1, max(0, p.y))

            px, py = p.x * w, p.y * h
            r = p.r * (1 + frame["bass"] * 5 + (3 if frame["beat"] else 0))
            hue = self.hue + px * 0.1
            color = _hsv_color(hue, sat, bri + 0.1)
            pygame.draw.circle(target, color, (int(px), int(py)), max(1, int(r)))

    # -- kaleidoscope: mirrored/rotated wedge of reactive shapes ------

    def _draw_kaleidoscope(self, target, frame, w, h):
        sat = self.settings.saturation
        bri = self.settings.brightness
        size = max(2, int(min(w, h) * 0.55))
        if self._kaleido_seed is None or self._kaleido_seed.get_size() != (size, size):
            self._kaleido_seed = pygame.Surface((size, size), pygame.SRCALPHA)
        seed = self._kaleido_seed
        seed.fill((0, 0, 0, 0))

        bands = (frame["bass"], frame["mid"], frame["treble"])
        for i in range(6):
            t = i / 6
            energy = bands[i % 3]
            r = 6 + energy * size * 0.35
            angle = self._time * (0.6 + i * 0.15) + t * 6.283
            px = size * 0.08 + math.cos(angle) * size * 0.4 * (0.3 + t)
            py = size * 0.08 + math.sin(angle) * size * 0.4 * (0.3 + t)
            color = _hsv_color(self.hue + t * 90, sat, min(1.0, bri + energy * 0.25))
            pygame.draw.circle(seed, (*color, 235), (int(px), int(py)), max(1, int(r)))

        segments = 8 + (2 if frame["beat"] else 0)
        rot_step = 360.0 / segments
        for i in range(segments):
            img = pygame.transform.flip(seed, True, False) if i % 2 else seed
            rotated = pygame.transform.rotate(img, rot_step * i + self.hue * 0.15)
            rect = rotated.get_rect(center=(w / 2, h / 2))
            target.blit(rotated, rect, special_flags=pygame.BLEND_RGBA_ADD)

    # -- halftone: dot-matrix columns lit like a VU meter -------------

    def _draw_halftone(self, target, frame, w, h):
        spectrum = frame.get("spectrum")
        if spectrum is None or len(spectrum) == 0:
            return
        sat = self.settings.saturation
        bri = self.settings.brightness
        cols, rows = 32, 18
        cell_w, cell_h = w / cols, h / rows
        step = max(1, len(spectrum) // cols)

        for gx in range(cols):
            v = float(spectrum[min(gx * step, len(spectrum) - 1)])
            lit_rows = v * rows
            hue = self.hue + gx * (360 / cols) * 0.5
            for gy in range(rows):
                from_bottom = rows - 1 - gy
                local = lit_rows - from_bottom
                if local <= 0:
                    continue
                r = cell_w * 0.5 * min(1.0, 0.35 + local * 1.5)
                color = _hsv_color(hue, sat, min(1.0, bri + local * 0.15))
                cx = gx * cell_w + cell_w / 2
                cy = gy * cell_h + cell_h / 2
                pygame.draw.circle(target, color, (int(cx), int(cy)), max(1, int(r)))

    # -- thermal: scrolling spectrogram through a heat-map palette ----

    def _draw_thermal(self, target, frame, w, h):
        spectrum = frame.get("spectrum")
        if spectrum is None or len(spectrum) == 0:
            return
        bins, rows = 96, 96
        if self._thermal_hist is None or self._thermal_hist.shape != (rows, bins):
            self._thermal_hist = np.zeros((rows, bins), dtype=np.float32)

        idx = np.linspace(0, len(spectrum) - 1, bins).astype(int)
        row = np.clip(spectrum[idx] * (0.6 + frame["bass"] * 0.9), 0.0, 1.0)
        self._thermal_hist = np.roll(self._thermal_hist, -1, axis=0)
        self._thermal_hist[-1] = row

        rgb = _thermal_rgb(self._thermal_hist)
        self._blit_field(target, rgb, w, h)

    # -- ferrofluid: a real 3D mesh — displaced icosphere, rotated, ---
    # -- perspective-projected, and rasterized with per-face lighting -
    #
    # Genuine geometry (not a 2D shading trick): an icosphere's vertices
    # are pushed outward along ~42 fixed "spike axis" directions spread
    # evenly over the whole sphere (audio-driven per axis), the mesh spins
    # continuously, and each triangle gets a real face normal (cross
    # product of two edges) lit with a fixed directional light — flat
    # shading, giving the low-poly/faceted look, rasterized triangle by
    # triangle with pygame.draw.polygon (software; no OpenGL dependency).

    def _ensure_ferrofluid_mesh(self):
        if self._ff_mesh_ready:
            return
        self._ff_verts, self._ff_faces = build_icosphere(3)  # 642 verts, 1280 faces
        self._ff_spike_axes, _ = build_icosphere(1)  # 42 evenly-spread spike directions
        self._ff_face_a = self._ff_faces[:, 0]
        self._ff_face_b = self._ff_faces[:, 1]
        self._ff_face_c = self._ff_faces[:, 2]
        self._ff_mesh_ready = True

    def _draw_ferrofluid(self, target, frame, w, h):
        self._ensure_ferrofluid_mesh()
        verts = self._ff_verts
        axes = self._ff_spike_axes
        n_axes = axes.shape[0]

        # -- audio-reactive displacement, in true 3D (every vertex moves
        # along its own direction from the mesh center) --
        bands = np.array([frame["bass"], frame["mid"], frame["treble"]], dtype=np.float32)
        axis_band = bands[np.arange(n_axes) % 3]
        axis_phase = np.arange(n_axes, dtype=np.float32) * 2.399963  # golden-angle spacing
        wobble = 0.5 + 0.5 * np.sin(self._time * (0.7 + 0.13 * np.arange(n_axes)) + axis_phase)
        axis_height = 0.06 + axis_band * (0.3 + 0.7 * wobble) * 0.95

        influence = np.clip(verts @ axes.T, 0.0, None) ** 26  # (V, n_axes), narrow -> sharp, pointed spikes
        # max (not sum) across axes: each vertex is pulled by whichever
        # single spike dominates it, so peaks stay peaks and valleys stay
        # low instead of every spike's influence piling up everywhere.
        spike_field = (influence * axis_height[None, :]).max(axis=1)

        base_radius = 0.48 * (1.0 + frame["bass"] * 0.1)
        radius = base_radius + spike_field
        positions = verts * radius[:, None]  # (V, 3) local-space displaced positions

        # -- spin the mesh; camera stays fixed, light stays fixed, so the
        # rotation is what actually proves this is real 3D geometry --
        self._ff_rot += 0.011 * self.settings.motion_speed
        cy, sy = math.cos(self._ff_rot), math.sin(self._ff_rot)
        x, y, z = positions[:, 0], positions[:, 1], positions[:, 2]
        x2 = x * cy + z * sy
        z2 = -x * sy + z * cy
        tilt = 0.4
        ct, st = math.cos(tilt), math.sin(tilt)
        y3 = y * ct - z2 * st
        z3 = y * st + z2 * ct
        cam_space = np.stack([x2, y3, z3], axis=1)  # (V, 3)

        # -- perspective projection --
        cam_dist = 3.2
        focal = min(w, h) * 1.25
        denom = cam_dist - cam_space[:, 2]
        screen_x = w / 2 + focal * cam_space[:, 0] / denom
        screen_y = h / 2 - focal * cam_space[:, 1] / denom
        screen = np.stack([screen_x, screen_y], axis=1)

        # -- per-face flat shading (real triangle normals) --
        fa, fb, fc = self._ff_face_a, self._ff_face_b, self._ff_face_c
        pa, pb, pc = cam_space[fa], cam_space[fb], cam_space[fc]
        normals = np.cross(pb - pa, pc - pa)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-9

        # Real ferrofluid reads as an almost-black, wet/oily surface: a dark
        # body with sharp glinting highlights, not a uniformly bright,
        # evenly-lit gem. Two specular lobes (broad sheen + a tight glint)
        # sell the "wet liquid metal" look; a per-face brightness jitter
        # (fixed, not animated) breaks up the perfectly smooth facets into
        # something closer to a rough/hammered liquid texture.
        light = np.array([-0.5, -0.35, 0.8], dtype=np.float32)
        light /= np.linalg.norm(light)
        view = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        n_dot_l = np.clip(normals @ light, 0.0, 1.0)
        half_vec = light + view
        half_vec /= np.linalg.norm(half_vec)
        n_dot_h = np.clip(normals @ half_vec, 0.0, 1.0)
        specular = n_dot_h ** 12 * 0.35 + n_dot_h ** 70 * 2.2
        rim = np.clip(1.0 - normals[:, 2], 0.0, 1.0) ** 2.5

        if self._ff_face_noise is None or len(self._ff_face_noise) != len(fa):
            self._ff_face_noise = np.random.default_rng(7).uniform(0.72, 1.18, size=len(fa)).astype(np.float32)

        sat = self.settings.saturation
        bri = self.settings.brightness
        hue_color = np.array(_hsv_color(self.hue, sat, min(1.0, bri + 0.1)), dtype=np.float32)
        body_color = hue_color * 0.22  # dark, hue-tinted body — not a bright flat color

        diffuse_shade = (0.05 + n_dot_l ** 1.6 * 0.55) * self._ff_face_noise
        colors = body_color[None, :] * diffuse_shade[:, None]
        colors += 255.0 * specular[:, None]
        colors += (hue_color * 0.25)[None, :] * rim[:, None]
        colors = np.clip(colors, 0, 255).astype(np.int32)

        # Backface culling (skip triangles facing away from the camera) +
        # painter's algorithm (draw far-to-near) — enough for this mostly-
        # convex, spiky-blob shape without needing a real z-buffer.
        visible = normals[:, 2] > 0.02
        depth = (pa[:, 2] + pb[:, 2] + pc[:, 2]) / 3.0
        order = np.argsort(depth)

        target.fill((250, 250, 252))
        for i in order:
            if not visible[i]:
                continue
            pts = (screen[fa[i]], screen[fb[i]], screen[fc[i]])
            pygame.draw.polygon(target, tuple(int(c) for c in colors[i]), pts)

    # -- metaballs: organic blobs from a summed-field, upscaled -------

    def _draw_metaballs(self, target, frame, w, h):
        grid_w, grid_h = 160, 90
        if self._mb_field_shape != (grid_w, grid_h):
            yy, xx = np.mgrid[0:grid_h, 0:grid_w]
            self._mb_xx = xx.astype(np.float32)
            self._mb_yy = yy.astype(np.float32)
            self._mb_field_shape = (grid_w, grid_h)

        bands = (frame["bass"], frame["mid"], frame["treble"])
        field = np.zeros((grid_h, grid_w), dtype=np.float32)
        for i in range(6):
            energy = bands[i % 3]
            t = self._time * (0.5 + i * 0.07) + i * 1.7
            bx = (0.5 + 0.35 * math.sin(t + i)) * grid_w
            by = (0.5 + 0.35 * math.cos(t * 0.8 + i * 1.3)) * grid_h
            radius = 6 + energy * 15
            d2 = (self._mb_xx - bx) ** 2 + (self._mb_yy - by) ** 2
            field += (radius * radius) / (d2 + 1.0)

        t_norm = np.clip(field * 0.9, 0.0, 1.0)
        rgb = self._hue_ramp_rgb(t_norm)
        self._blit_field(target, rgb, w, h)

    def _hue_ramp_rgb(self, t):
        sat = self.settings.saturation
        bri = self.settings.brightness
        top = np.array(_hsv_color(self.hue, sat, min(1.0, bri + 0.35)), dtype=np.float32)
        mid = np.array(_hsv_color(self.hue + 25, sat, bri), dtype=np.float32)
        low = np.array([4.0, 4.0, 10.0], dtype=np.float32)
        t3 = t[..., None]
        lo_half = low + (mid - low) * np.clip(t3 / 0.5, 0, 1)
        hi_half = mid + (top - mid) * np.clip((t3 - 0.5) / 0.5, 0, 1)
        c = np.where(t3 < 0.5, lo_half, hi_half)
        return np.clip(c, 0, 255).astype(np.uint8)

    def _blit_field(self, target, rgb_hw3, w, h):
        arr = np.transpose(rgb_hw3, (1, 0, 2))  # (rows,cols,3) -> (width,height,3) for surfarray
        surf = pygame.surfarray.make_surface(arr)
        surf = pygame.transform.smoothscale(surf, (w, h))
        target.blit(surf, (0, 0))

    def _blit_field_square(self, target, rgb_hw3, w, h, bg):
        """Like _blit_field, but keeps the field's square aspect ratio
        (scaled to fit, centered) instead of stretching it — needed for
        anything meant to look like a physical plate/object rather than a
        full-bleed texture."""
        target.fill(bg)
        size = min(w, h)
        arr = np.transpose(rgb_hw3, (1, 0, 2))
        surf = pygame.surfarray.make_surface(arr)
        surf = pygame.transform.smoothscale(surf, (size, size))
        target.blit(surf, ((w - size) // 2, (h - size) // 2))

    # -- mosaic: bold blocky 2D equalizer grid -------------------------

    def _draw_mosaic(self, target, frame, w, h):
        spectrum = frame.get("spectrum")
        if spectrum is None or len(spectrum) == 0:
            return
        sat = self.settings.saturation
        bri = self.settings.brightness
        cols, rows = 24, 14
        cell_w, cell_h = w / cols, h / rows
        n = len(spectrum)

        for gy in range(rows):
            for gx in range(cols):
                idx = int((gx + gy * cols) / (cols * rows) * n) % n
                v = float(spectrum[idx])
                if v < 0.08:
                    continue
                hue = self.hue + (gx + gy) * 6
                color = _hsv_color(hue, sat, min(1.0, bri + v * 0.3))
                scale = 0.5 + v * 0.5
                rw, rh = cell_w * scale, cell_h * scale
                rx = gx * cell_w + (cell_w - rw) / 2
                ry = gy * cell_h + (cell_h - rh) / 2
                pygame.draw.rect(target, color, (int(rx), int(ry), max(1, int(rw)), max(1, int(rh))))

    # -- sand: Chladni-plate cymatics — sand grains physically migrate ---
    # -- away from a vibrating plate's antinodes onto its nodal lines ----
    #
    # A_{m,n}(x,y) = sin(m*pi*x)*sin(n*pi*y) - sin(n*pi*x)*sin(m*pi*y) is
    # the displacement of a vibrating square plate driven at mode (m, n) —
    # the real equation behind the classic "sand on a speaker" cymatics
    # demo. A real plate driven by a complex tone (not a pure sine) forms
    # the *superposition* of every mode present in that tone — so instead
    # of reducing the song to two numbers (bass, treble) and picking a
    # single (m, n), we split the live spectrum into several frequency
    # bands, assign each one a mode pair (low bands -> coarse/low modes,
    # high bands -> fine/high modes), and sum A_{m,n} weighted by how much
    # energy is actually in that band right now. The plate shape — and so
    # the pattern the sand settles into — is then a direct reflection of
    # the song's real frequency content, not a stand-in for it.
    _SAND_MODE_PAIRS = ((2, 3), (3, 4), (4, 6), (5, 7), (6, 9), (7, 10), (8, 11))

    def _ensure_sand(self):
        if self._sand_pos is not None:
            return
        n = 5000
        self._sand_pos = np.random.default_rng(11).uniform(0.03, 0.97, size=(n, 2)).astype(np.float32)
        self._sand_rng = np.random.default_rng(12)

    def _draw_sand(self, target, frame, w, h):
        self._ensure_sand()
        pos = self._sand_pos
        spectrum = frame.get("spectrum")
        if spectrum is None or len(spectrum) == 0:
            return

        n_bands = len(self._SAND_MODE_PAIRS)
        # Log-spaced bin edges: audio energy (and perceptual resolution)
        # concentrates at low frequencies, so equal-Hz bands would leave
        # the higher mode pairs almost always silent.
        edges = np.unique(np.geomspace(1, len(spectrum) - 1, n_bands + 1).astype(int))
        # max, not mean: the higher (log-spaced) bands span hundreds of
        # bins, so a real narrowband peak there would get averaged down to
        # nothing against a mostly-silent range — max keeps it visible.
        band_energy = np.array([
            float(spectrum[edges[i]:max(edges[i + 1], edges[i] + 1)].max())
            for i in range(len(edges) - 1)
        ], dtype=np.float32)

        if self._sand_weights is None or len(self._sand_weights) != len(band_energy):
            self._sand_weights = band_energy.copy()
        blend = 0.02 + self.settings.reactivity * 0.05
        self._sand_weights += (band_energy - self._sand_weights) * blend
        weights = self._sand_weights / (self._sand_weights.sum() + 1e-6)

        x, y = pos[:, 0], pos[:, 1]
        pix, piy = np.pi * x, np.pi * y
        amp = np.zeros_like(x)
        d_amp_dx = np.zeros_like(x)
        d_amp_dy = np.zeros_like(x)
        for (m, n), wgt in zip(self._SAND_MODE_PAIRS, weights):
            if wgt < 0.01:
                continue
            sin_mx, cos_mx = np.sin(m * pix), np.cos(m * pix)
            sin_ny, cos_ny = np.sin(n * piy), np.cos(n * piy)
            sin_nx, cos_nx = np.sin(n * pix), np.cos(n * pix)
            sin_my, cos_my = np.sin(m * piy), np.cos(m * piy)
            amp += wgt * (sin_mx * sin_ny - sin_nx * sin_my)
            d_amp_dx += wgt * (m * np.pi * cos_mx * sin_ny - n * np.pi * cos_nx * sin_my)
            d_amp_dy += wgt * (n * np.pi * sin_mx * cos_ny - m * np.pi * sin_nx * cos_my)

        step = 0.0011
        pos[:, 0] -= amp * d_amp_dx * step
        pos[:, 1] -= amp * d_amp_dy * step

        # Vibration noise: grains skitter more on beats/loud passages,
        # settle still and sharp during quiet ones — just like real sand.
        shake = 0.0009 + frame["level"] * 0.006 + (0.012 if frame["beat"] else 0)
        pos += self._sand_rng.standard_normal(pos.shape).astype(np.float32) * shake
        np.clip(pos, 0.01, 0.99, out=pos)

        grid = 260
        xi = np.clip((pos[:, 0] * grid).astype(np.int32), 0, grid - 1)
        yi = np.clip((pos[:, 1] * grid).astype(np.int32), 0, grid - 1)
        density = np.zeros((grid, grid), dtype=np.float32)
        np.add.at(density, (yi, xi), 1.0)
        density = np.clip(density, 0.0, 1.0)

        sat = self.settings.saturation
        bri = self.settings.brightness
        grain_color = np.array(_hsv_color(self.hue, sat * 0.6, min(1.0, bri + 0.35)), dtype=np.float32)
        bg = np.array([9.0, 9.0, 15.0], dtype=np.float32)
        rgb = bg[None, None, :] * (1 - density[..., None]) + grain_color[None, None, :] * density[..., None]

        self._blit_field_square(target, rgb.astype(np.uint8), w, h, bg=(9, 9, 15))

    _DRAWERS = {
        "bars": _draw_bars,
        "radial": _draw_radial,
        "particles": _draw_particles,
        "kaleidoscope": _draw_kaleidoscope,
        "halftone": _draw_halftone,
        "thermal": _draw_thermal,
        "ferrofluid": _draw_ferrofluid,
        "metaballs": _draw_metaballs,
        "mosaic": _draw_mosaic,
        "sand": _draw_sand,
    }
