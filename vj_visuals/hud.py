"""Small on-screen overlay: level meters, BPM, mode and controls reminder."""
import pygame

from .theme import ACCENT, ACCENT2, DIVIDER, FAINT, FG, MUTED, PANEL_BG, PANEL_BORDER, RADIUS, TRACK

PANEL_SIZE = (272, 214)


class Hud:
    def __init__(self):
        pygame.font.init()
        self.font = pygame.font.SysFont("Arial", 13)
        self.font_small = pygame.font.SysFont("Arial", 11)
        self.font_bold = pygame.font.SysFont("Arial", 16, bold=True)
        self.visible = True
        # Built once and reused every frame instead of allocating a new
        # per-pixel-alpha Surface 60+ times a second.
        self._panel = pygame.Surface(PANEL_SIZE, pygame.SRCALPHA)
        pygame.draw.rect(self._panel, PANEL_BG, self._panel.get_rect(), border_radius=RADIUS)
        pygame.draw.rect(self._panel, PANEL_BORDER, self._panel.get_rect(), width=1, border_radius=RADIUS)
        self._divider_surf = pygame.Surface((PANEL_SIZE[0] - 28, 1), pygame.SRCALPHA)
        self._divider_surf.fill(DIVIDER)

    def toggle(self):
        self.visible = not self.visible

    def render(self, screen, frame, mode, source_label):
        if not self.visible:
            return

        screen.blit(self._panel, (12, 12))

        x, y = 26, 24
        self._text(screen, "VJ Visuals Generator", (x, y), self.font_bold, FG)
        y += 20
        pygame.draw.rect(screen, ACCENT, (x, y, 28, 3), border_radius=2)
        y += 12
        self._text(screen, source_label, (x, y), self.font_small, MUTED)
        y += 24

        for label, value in (
            ("Level", frame["level"]),
            ("Bass", frame["bass"]),
            ("Mid", frame["mid"]),
            ("Treble", frame["treble"]),
        ):
            self._meter(screen, label, value, (x, y))
            y += 19

        y += 8
        self._divider(screen, x, y)
        y += 12

        bpm_text = f"{round(frame['bpm'])}" if frame["bpm"] > 0 else "--"
        self._text(screen, "BPM", (x, y + 3), self.font_small, FAINT)
        self._text(screen, bpm_text, (x + 34, y - 3), self.font_bold, FG)
        beat_x = x + PANEL_SIZE[0] - 26 - 20
        dot_color = ACCENT if frame["beat"] else TRACK
        pygame.draw.circle(screen, dot_color, (beat_x, y + 6), 5)
        y += 26

        self._divider(screen, x, y)
        y += 10
        self._text(screen, f"Mode: {mode}", (x, y), self.font_small, MUTED)
        y += 16
        self._text(screen, "1-9 / [ ] modes · C controls · H hide", (x, y), self.font_small, FAINT)
        y += 15
        self._text(screen, "F fullscreen · Q quit", (x, y), self.font_small, FAINT)

    def _text(self, screen, text, pos, font, color):
        screen.blit(font.render(text, True, color), pos)

    def _divider(self, screen, x, y):
        screen.blit(self._divider_surf, (x, y))

    def _meter(self, screen, label, value, pos):
        x, y = pos
        self._text(screen, label, (x, y), self.font_small, MUTED)
        bar_x, bar_w, bar_h = x + 58, 154, 7
        pygame.draw.rect(screen, TRACK, (bar_x, y + 3, bar_w, bar_h), border_radius=3)
        fill_w = max(0, min(bar_w, int(bar_w * value)))
        if fill_w > 0:
            color = ACCENT2 if value < 0.55 else ACCENT
            pygame.draw.rect(screen, color, (bar_x, y + 3, fill_w, bar_h), border_radius=3)
        pct = f"{int(round(value * 100))}"
        pct_surf = self.font_small.render(pct, True, FAINT)
        screen.blit(pct_surf, (bar_x + bar_w + 8, y))
