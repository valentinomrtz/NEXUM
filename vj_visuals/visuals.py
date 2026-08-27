"""Pygame renderer with nine audio-reactive visual modes, plus a crossfade
transition whenever the active mode changes.

bars/radial/particles are simple shape-mapping visualizers; the other six
(kaleidoscope, halftone, thermal, ferrofluid, metaballs, mosaic) are
inspired by the actual tool categories of a reference VJ/motion-graphics
site (kaleidoscope grid/mirror controls, a "Halftone" tool, "Ferrofluid" /
"Ferrofluid Spikes" tools, a "Metaball" ("Molecules") tool, a "Thermal"
tool, and "Pixelator"/"Brutalist" blocky tools) reimplemented from scratch
here as real-time, pure-pygame/numpy renderers rather than the WebGL
shaders that site uses. "ferrofluid" fakes real 3D shading (a per-pixel
height-field + lighting normal, no 3D engine) for a lit, shiny sphere look.
"""
import colorsys
import math
import random

import numpy as np
import pygame
import pygame.surfarray

from .settings import VisualSettings

MODES = (
    "bars", "radial", "particles",
    "kaleidoscope", "halftone", "thermal", "ferrofluid", "metaballs", "mosaic",
)

# Modes that paint the whole frame themselves each call (a field/image, not
# incremental shapes) — they skip the shared dark trail background.
_FULL_REDRAW_MODES = ("thermal", "metaballs", "ferrofluid")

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
        self._ff_field_size = None
        self._ff_nx = self._ff_ny = self._ff_r = self._ff_theta = None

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

    # -- ferrofluid: fake-3D lit sphere with audio-driven spikes ------
    #
    # No 3D engine involved: a height field z(x,y) = sqrt(R(theta)^2 - r^2)
    # over a disc gives a hemisphere; its per-pixel gradient is a surface
    # normal, and a standard Lambert+specular dot-product against a fixed
    # light direction produces real-looking shading — the classic "fake
    # sphere" shader trick, done here in numpy instead of GLSL.

    def _draw_ferrofluid(self, target, frame, w, h):
        grid = 240
        if self._ff_field_size != grid:
            yy, xx = np.mgrid[0:grid, 0:grid]
            self._ff_nx = (xx / (grid - 1) * 2 - 1).astype(np.float32)
            self._ff_ny = (yy / (grid - 1) * 2 - 1).astype(np.float32)
            self._ff_r = np.sqrt(self._ff_nx ** 2 + self._ff_ny ** 2)
            self._ff_theta = np.arctan2(self._ff_ny, self._ff_nx)
            self._ff_field_size = grid

        r, theta = self._ff_r, self._ff_theta

        spikes = 5 + int(frame["treble"] * 10)
        base_radius = 0.6 * (1 + frame["bass"] * 0.18)
        wave = np.sin(theta * spikes + self._time * 1.5)
        spike_amt = np.clip(wave, 0.0, None) ** 2
        r_eff = base_radius + spike_amt * 0.3 * (0.3 + frame["level"])

        z = np.sqrt(np.clip(r_eff ** 2 - r ** 2, 0.0, None))
        # np.gradient defaults to "per array index", not "per unit of the
        # nx/ny coordinate space" (which spans -1..1 over `grid` samples) —
        # without this spacing, slopes come out ~grid/2x too small and the
        # sphere reads as flat instead of shaded.
        dzdy, dzdx = np.gradient(z, 2.0 / (grid - 1))
        inv_len = 1.0 / np.sqrt(dzdx ** 2 + dzdy ** 2 + 1.0)
        nx3, ny3, nz3 = -dzdx * inv_len, -dzdy * inv_len, inv_len

        light = np.array([-0.55, -0.5, 0.67], dtype=np.float32)
        light /= np.linalg.norm(light)
        n_dot_l = np.clip(nx3 * light[0] + ny3 * light[1] + nz3 * light[2], 0.0, 1.0)
        diffuse = n_dot_l
        specular = n_dot_l ** 40
        rim = np.clip(1.0 - nz3, 0.0, 1.0) ** 3  # fresnel-ish glow near the silhouette edge

        sat = self.settings.saturation
        bri = self.settings.brightness
        base_color = np.array(_hsv_color(self.hue, sat, min(1.0, bri + 0.1)), dtype=np.float32)

        shade = 0.12 + diffuse * 0.95
        shaded = base_color[None, None, :] * shade[..., None]
        shaded += 255.0 * (specular[..., None] * 1.5)
        shaded += (base_color * 0.35)[None, None, :] * rim[..., None]
        shaded = np.clip(shaded, 0.0, 255.0)

        # Soft anti-aliased edge instead of a jagged boolean silhouette.
        alpha = np.clip((r_eff - r) / 0.02, 0.0, 1.0)[..., None]
        white = np.array([250.0, 250.0, 252.0], dtype=np.float32)
        rgb = (white * (1 - alpha) + shaded * alpha).astype(np.uint8)

        self._blit_field_square(target, rgb, w, h, bg=(250, 250, 252))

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
        """Like _blit_field, but preserves the field's square aspect ratio
        (scaled to fit, centered) instead of stretching it to fill a
        non-square window — needed for anything meant to read as a round
        3D object rather than a full-bleed grid/texture."""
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
    }
