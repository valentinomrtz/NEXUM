"""Interactive control panel: sliders for color/speed/frequency parameters,
plus a clickable, scrollable preset list. Hand-rolled on plain pygame
primitives (no extra dependency) — kept deliberately simple/cheap to draw
since it's only on screen while the user is actively tweaking.
"""
import colorsys

import pygame

from .theme import (
    ACCENT, ACCENT2, DIVIDER, FAINT, FG, MUTED, PANEL_BG, PANEL_BORDER,
    RADIUS, RADIUS_SM, TRACK,
)
from .visuals import MODES

PANEL_WIDTH = 300
MODE_COLS = 3
MODE_BTN_H = 26
MODE_BTN_GAP = 6


def _swatch_color(hue_deg):
    r, g, b = colorsys.hsv_to_rgb((hue_deg % 360) / 360.0, 0.75, 0.95)
    return int(r * 255), int(g * 255), int(b * 255)


class Slider:
    def __init__(self, label, getter, setter, vmin, vmax, fmt="{:.2f}"):
        self.label = label
        self.getter = getter
        self.setter = setter
        self.vmin = vmin
        self.vmax = vmax
        self.fmt = fmt
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.dragging = False

    def _set_from_x(self, x):
        t = (x - self.rect.x) / max(1, self.rect.width)
        t = min(1.0, max(0.0, t))
        self.setter(self.vmin + t * (self.vmax - self.vmin))

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.dragging = True
                self._set_from_x(event.pos[0])
                return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.dragging:
                self.dragging = False
                return True
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            self._set_from_x(event.pos[0])
            return True
        return False

    def render(self, screen, font, x, y, w):
        track_h = 6
        track_y = y + 17
        # Hit area is taller than the visible track so it's easy to grab.
        self.rect = pygame.Rect(x, track_y - 8, w, track_h + 16)

        value = self.getter()
        t = 0.0 if self.vmax == self.vmin else (value - self.vmin) / (self.vmax - self.vmin)
        t = min(1.0, max(0.0, t))

        pygame.draw.rect(screen, TRACK, (x, track_y, w, track_h), border_radius=3)
        fill_w = int(w * t)
        if fill_w > 0:
            color = ACCENT if self.dragging else ACCENT2
            pygame.draw.rect(screen, color, (x, track_y, fill_w, track_h), border_radius=3)
        handle_r = 7 if self.dragging else 6
        pygame.draw.circle(screen, (18, 18, 24), (x + fill_w, track_y + track_h // 2), handle_r + 1)
        pygame.draw.circle(screen, (255, 255, 255), (x + fill_w, track_y + track_h // 2), handle_r)

        label = font.render(self.label, True, MUTED)
        screen.blit(label, (x, y))
        value_surf = font.render(self.fmt.format(value), True, FG)
        screen.blit(value_surf, (x + w - value_surf.get_width(), y))


class ModeButton:
    def __init__(self, mode):
        self.mode = mode
        self.rect = pygame.Rect(0, 0, 0, 0)

    def handle_event(self, event, on_click):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                on_click(self.mode)
                return True
        return False

    def render(self, screen, font, rect, active, hovered):
        self.rect = rect
        if active:
            bg = ACCENT
        elif hovered:
            bg = (66, 66, 82)
        else:
            bg = TRACK
        pygame.draw.rect(screen, bg, rect, border_radius=RADIUS_SM)
        color = (20, 20, 26) if active else FG
        label = font.render(self.mode, True, color)
        lw, lh = label.get_size()
        # Shrink-to-fit: a couple of mode names are wider than the button.
        if lw > rect.width - 6:
            label = pygame.transform.smoothscale(label, (rect.width - 6, lh))
            lw, lh = label.get_size()
        screen.blit(label, (rect.x + (rect.width - lw) // 2, rect.y + (rect.height - lh) // 2))


class ControlPanel:
    ROW_H = 22

    def __init__(self, settings, renderer, presets):
        self.settings = settings
        self.renderer = renderer
        self.presets = presets
        self.visible = False
        self.active_preset_index = 0
        self.preset_scroll = 0

        pygame.font.init()
        self.font = pygame.font.SysFont("Arial", 13)
        self.font_small = pygame.font.SysFont("Arial", 12)
        self.font_bold = pygame.font.SysFont("Arial", 16, bold=True)
        self.font_section = pygame.font.SysFont("Arial", 12, bold=True)

        self.mode_buttons = [ModeButton(m) for m in MODES]

        s = self.settings
        self.sliders = [
            Slider("Hue Speed", lambda: s.hue_speed, self._setter("hue_speed"), 0.0, 3.0),
            Slider("Saturation", lambda: s.saturation, self._setter("saturation"), 0.0, 1.0),
            Slider("Brightness", lambda: s.brightness, self._setter("brightness"), 0.1, 1.0),
            Slider("Motion Speed", lambda: s.motion_speed, self._setter("motion_speed"), 0.2, 3.0),
            Slider("Reactivity", lambda: s.reactivity, self._setter("reactivity"), 0.1, 0.95),
            Slider("Gain", lambda: s.gain, self._setter("gain"), 0.3, 3.0),
            Slider("Bass/Mid Hz", lambda: s.bass_mid_hz, self._setter("bass_mid_hz"), 60, 500, "{:.0f}"),
            Slider("Mid/Treble Hz", lambda: s.mid_treble_hz, self._setter("mid_treble_hz"), 600, 8000, "{:.0f}"),
            Slider("Beat Sensitivity", lambda: s.beat_sensitivity, self._setter("beat_sensitivity"), 0.5, 2.0),
        ]
        self._preset_rects = []  # [(rect, index), ...], rebuilt each render
        self._panel_cache = None
        self._panel_cache_size = None
        self._divider_surf = pygame.Surface((PANEL_WIDTH - 32, 1), pygame.SRCALPHA)
        self._divider_surf.fill(DIVIDER)

    def _setter(self, field):
        def _set(v):
            setattr(self.settings, field, v)
        return _set

    def toggle(self):
        self.visible = not self.visible

    def apply_preset(self, index):
        index = max(0, min(len(self.presets) - 1, index))
        self.presets[index].apply(self.settings, self.renderer)
        self.active_preset_index = index

    def next_preset(self):
        self.apply_preset((self.active_preset_index + 1) % len(self.presets))

    def prev_preset(self):
        self.apply_preset((self.active_preset_index - 1) % len(self.presets))

    def handle_event(self, event):
        if event.type == pygame.MOUSEWHEEL and self.visible:
            self.preset_scroll = max(0, self.preset_scroll - event.y)
            return True

        if not self.visible:
            return False

        consumed = False
        for btn in self.mode_buttons:
            if btn.handle_event(event, lambda m: setattr(self.renderer, "mode", m)):
                consumed = True

        for slider in self.sliders:
            if slider.handle_event(event):
                consumed = True

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for rect, idx in self._preset_rects:
                if rect.collidepoint(event.pos):
                    self.apply_preset(idx)
                    consumed = True
                    break

        return consumed

    def _section(self, screen, x, y, label):
        pygame.draw.rect(screen, ACCENT, (x, y + 2, 3, 12), border_radius=1)
        screen.blit(self.font_section.render(label.upper(), True, MUTED), (x + 9, y))

    def _get_panel_surface(self, size):
        if self._panel_cache is None or self._panel_cache_size != size:
            surf = pygame.Surface(size, pygame.SRCALPHA)
            pygame.draw.rect(surf, PANEL_BG, surf.get_rect(), border_radius=RADIUS)
            pygame.draw.rect(surf, PANEL_BORDER, surf.get_rect(), width=1, border_radius=RADIUS)
            self._panel_cache = surf
            self._panel_cache_size = size
        return self._panel_cache

    def render(self, screen):
        if not self.visible:
            return

        sw, sh = screen.get_size()
        panel_x = sw - PANEL_WIDTH - 12
        panel_y = 12
        panel_h = sh - 24
        if panel_x < 0 or panel_h <= 0:
            return

        screen.blit(self._get_panel_surface((PANEL_WIDTH, panel_h)), (panel_x, panel_y))
        mouse_pos = pygame.mouse.get_pos()

        x = panel_x + 16
        y = panel_y + 14
        screen.blit(self.font_bold.render("Controls", True, FG), (x, y))
        y += 28

        self._section(screen, x, y, "Shape")
        y += 20
        content_w = PANEL_WIDTH - 32
        btn_w = (content_w - MODE_BTN_GAP * (MODE_COLS - 1)) / MODE_COLS
        for i, btn in enumerate(self.mode_buttons):
            col, row = i % MODE_COLS, i // MODE_COLS
            bx = x + col * (btn_w + MODE_BTN_GAP)
            by = y + row * (MODE_BTN_H + MODE_BTN_GAP)
            rect = pygame.Rect(int(bx), int(by), int(btn_w), MODE_BTN_H)
            btn.render(screen, self.font_small, rect, btn.mode == self.renderer.mode, rect.collidepoint(mouse_pos))
        rows = -(-len(self.mode_buttons) // MODE_COLS)  # ceil
        y += rows * (MODE_BTN_H + MODE_BTN_GAP) + 6

        self._divider(screen, x, y)
        y += 14

        self._section(screen, x, y, "Color / Speed / Frequency")
        y += 22

        for slider in self.sliders:
            slider.render(screen, self.font, x, y, PANEL_WIDTH - 32)
            y += 32

        y += 6
        self._divider(screen, x, y)
        y += 14

        self._section(screen, x, y, f"Presets ({len(self.presets)})")
        y += 22

        list_top = y
        list_bottom = panel_y + panel_h - 12
        visible_rows = max(1, (list_bottom - list_top) // self.ROW_H)
        max_scroll = max(0, len(self.presets) - visible_rows)
        self.preset_scroll = max(0, min(self.preset_scroll, max_scroll))
        start = self.preset_scroll
        end = min(len(self.presets), start + visible_rows)

        self._preset_rects = []
        row_y = list_top
        for i in range(start, end):
            preset = self.presets[i]
            row_rect = pygame.Rect(x - 6, row_y, PANEL_WIDTH - 24, self.ROW_H - 2)
            active = i == self.active_preset_index
            hovered = row_rect.collidepoint(mouse_pos)
            if active:
                pygame.draw.rect(screen, ACCENT, row_rect, border_radius=RADIUS_SM)
            elif hovered:
                pygame.draw.rect(screen, (36, 36, 46), row_rect, border_radius=RADIUS_SM)
            swatch = _swatch_color(preset.hue_start)
            pygame.draw.circle(screen, swatch, (x + 6, row_y + row_rect.height // 2), 4)
            text_color = (20, 20, 26) if active else (FG if hovered else MUTED)
            screen.blit(self.font_small.render(preset.name, True, text_color), (x + 18, row_y + 3))
            self._preset_rects.append((row_rect, i))
            row_y += self.ROW_H

        if len(self.presets) > visible_rows:
            hint = f"{start + 1}-{end} / {len(self.presets)}  (scroll)"
            screen.blit(self.font_small.render(hint, True, FAINT), (x, list_bottom - 15))

    def _divider(self, screen, x, y):
        screen.blit(self._divider_surf, (x, y))
