"""Pygame renderer with a few audio-reactive visual modes."""
import colorsys
import random

import pygame

from .settings import VisualSettings

MODES = ("bars", "radial", "particles")


def _hsv_color(hue_deg, s, v):
    s = min(1.0, max(0.0, s))
    v = min(1.0, max(0.0, v))
    r, g, b = colorsys.hsv_to_rgb((hue_deg % 360) / 360.0, s, v)
    return int(r * 255), int(g * 255), int(b * 255)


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
        self.hue = 200.0
        self.particles = [Particle() for _ in range(n_particles)]
        self._fade = None
        self._build_fade_surface()

    def resize(self, w, h):
        self.screen = pygame.display.get_surface()
        self._build_fade_surface()

    def _build_fade_surface(self):
        w, h = self.screen.get_size()
        self._fade = pygame.Surface((w, h))
        self._fade.fill((6, 6, 12))

    def render(self, frame):
        w, h = self.screen.get_size()
        if w == 0 or h == 0:
            return

        hue_speed = self.settings.hue_speed
        self.hue = (
            self.hue + (0.15 + frame["bass"] * 0.6 + (12 if frame["beat"] else 0)) * hue_speed
        ) % 360

        self._fade.set_alpha(140 if frame["beat"] else 56)
        self.screen.blit(self._fade, (0, 0))

        if self.mode == "radial":
            self._draw_radial(frame, w, h)
        elif self.mode == "particles":
            self._draw_particles(frame, w, h)
        else:
            self._draw_bars(frame, w, h)

        if frame["beat"]:
            flash = pygame.Surface((w, h))
            flash.fill((255, 255, 255))
            flash.set_alpha(15)
            self.screen.blit(flash, (0, 0))

    def _draw_bars(self, frame, w, h):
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
                self.screen, color,
                (int(i * bw + 1), int(h - bar_h), max(1, int(bw - 2)), int(bar_h)),
            )

    def _draw_radial(self, frame, w, h):
        sat = self.settings.saturation
        bri = self.settings.brightness
        cx, cy = w / 2, h / 2
        base_r = min(w, h) * (0.12 + frame["bass"] * 0.12)

        for ring, energy in enumerate((frame["bass"], frame["mid"], frame["treble"])):
            radius = base_r + ring * base_r * 0.9 + energy * min(w, h) * 0.28
            hue = self.hue + ring * 60
            color = _hsv_color(hue, sat, bri + 0.05)
            width = max(1, int(2 + energy * 10))
            pygame.draw.circle(self.screen, color, (int(cx), int(cy)), max(1, int(radius)), width)

        if frame["beat"]:
            pygame.draw.circle(
                self.screen, (255, 255, 255), (int(cx), int(cy)), max(1, int(base_r * 1.6)), 4
            )

    def _draw_particles(self, frame, w, h):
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
            pygame.draw.circle(self.screen, color, (int(px), int(py)), max(1, int(r)))
