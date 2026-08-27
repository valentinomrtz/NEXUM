"""Small on-screen overlay: level meters, BPM, mode and controls reminder."""
import pygame

from .theme import ACCENT, FG, MUTED, PANEL_BG

PANEL_SIZE = (260, 200)


class Hud:
    def __init__(self):
        pygame.font.init()
        self.font = pygame.font.SysFont("Arial", 14)
        self.font_bold = pygame.font.SysFont("Arial", 16, bold=True)
        self.visible = True
        # Built once and reused every frame instead of allocating a new
        # per-pixel-alpha Surface 60+ times a second.
        self._panel = pygame.Surface(PANEL_SIZE, pygame.SRCALPHA)
        self._panel.fill(PANEL_BG)

    def toggle(self):
        self.visible = not self.visible

    def render(self, screen, frame, mode, source_label):
        if not self.visible:
            return

        screen.blit(self._panel, (12, 12))

        x, y = 24, 20
        self._text(screen, "VJ Visuals Generator", (x, y), self.font_bold, FG)
        y += 22
        self._text(screen, source_label, (x, y), self.font, MUTED)
        y += 26

        for label, value in (
            ("Level", frame["level"]),
            ("Bass", frame["bass"]),
            ("Mid", frame["mid"]),
            ("Treble", frame["treble"]),
        ):
            self._meter(screen, label, value, (x, y))
            y += 20

        y += 6
        bpm_text = f"BPM: {round(frame['bpm'])}" if frame["bpm"] > 0 else "BPM: --"
        self._text(screen, bpm_text, (x, y), self.font, FG)
        y += 22
        self._text(screen, f"Mode: {mode}  (1-9, [ ])", (x, y), self.font, MUTED)
        y += 18
        self._text(screen, "F fullscreen · H hide · C controls · Q quit", (x, y), self.font, MUTED)

    def _text(self, screen, text, pos, font, color):
        screen.blit(font.render(text, True, color), pos)

    def _meter(self, screen, label, value, pos):
        x, y = pos
        self._text(screen, label, (x, y), self.font, MUTED)
        bar_x, bar_w, bar_h = x + 60, 160, 8
        pygame.draw.rect(screen, (52, 52, 64), (bar_x, y + 4, bar_w, bar_h))
        fill_w = max(0, min(bar_w, int(bar_w * value)))
        if fill_w > 0:
            pygame.draw.rect(screen, ACCENT, (bar_x, y + 4, fill_w, bar_h))
