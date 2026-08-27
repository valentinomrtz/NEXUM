"""Live-tunable visual settings, plus a library of presets.

`VisualSettings` holds the parameters the control panel's sliders bind to
(colors and reactive "feel"); the analyzer and renderer read it every frame,
so changes apply instantly. `Preset` bundles a full look (visual mode,
starting hue, and every slider value) under a name, applied in one shot.
"""
from dataclasses import dataclass


@dataclass
class VisualSettings:
    hue_speed: float = 1.0        # 0..3   multiplier on color-rotation speed
    saturation: float = 0.9       # 0..1
    brightness: float = 0.55      # 0.1..1 (HSV value)
    motion_speed: float = 1.0     # 0.2..3 multiplier on particle/motion speed
    reactivity: float = 0.55      # 0.1..0.95  higher = snappier, less smoothing
    gain: float = 1.0             # 0.3..3  input gain applied before analysis
    bass_mid_hz: float = 150.0    # 60..500    bass/mid crossover
    mid_treble_hz: float = 2000.0  # 600..8000  mid/treble crossover
    beat_sensitivity: float = 1.0  # 0.5..2  lower = more beats detected


@dataclass
class Preset:
    name: str
    mode: str
    hue_start: float
    hue_speed: float
    saturation: float
    brightness: float
    motion_speed: float
    reactivity: float
    gain: float
    bass_mid_hz: float
    mid_treble_hz: float
    beat_sensitivity: float

    def apply(self, settings: VisualSettings, renderer):
        renderer.mode = self.mode
        renderer.hue = self.hue_start
        settings.hue_speed = self.hue_speed
        settings.saturation = self.saturation
        settings.brightness = self.brightness
        settings.motion_speed = self.motion_speed
        settings.reactivity = self.reactivity
        settings.gain = self.gain
        settings.bass_mid_hz = self.bass_mid_hz
        settings.mid_treble_hz = self.mid_treble_hz
        settings.beat_sensitivity = self.beat_sensitivity


PRESETS = [
    Preset("Classic", "bars", 200, 1.0, 0.90, 0.55, 1.0, 0.55, 1.0, 150, 2000, 1.0),
    Preset("Neon Pulse", "particles", 320, 1.4, 0.95, 0.60, 1.6, 0.60, 1.2, 150, 2000, 0.8),
    Preset("Deep Bass Ocean", "radial", 200, 0.4, 0.80, 0.45, 0.6, 0.50, 1.4, 200, 1800, 0.7),
    Preset("Strobe Riot", "bars", 0, 2.5, 1.00, 0.65, 2.2, 0.85, 1.3, 120, 2500, 0.6),
    Preset("Chill Wave", "particles", 190, 0.3, 0.60, 0.50, 0.5, 0.35, 1.0, 150, 2000, 1.3),
    Preset("Rainbow Storm", "radial", 0, 2.0, 1.00, 0.60, 1.2, 0.65, 1.1, 150, 2000, 0.9),
    Preset("Monochrome Pulse", "bars", 0, 0.0, 0.00, 0.70, 1.0, 0.55, 1.0, 150, 2000, 1.0),
    Preset("Bass Cannon", "particles", 15, 0.8, 0.90, 0.55, 2.5, 0.70, 1.6, 250, 1500, 0.6),
    Preset("Treble Sparkle", "particles", 180, 1.6, 0.85, 0.65, 1.3, 0.60, 1.2, 100, 3500, 1.1),
    Preset("Slow Motion Trance", "radial", 260, 0.5, 0.75, 0.50, 0.35, 0.30, 1.0, 150, 2000, 1.4),
    Preset("Acid Rave", "bars", 100, 3.0, 1.00, 0.60, 2.8, 0.90, 1.4, 130, 2200, 0.55),
    Preset("Sunset Groove", "particles", 25, 0.6, 0.80, 0.55, 1.0, 0.50, 1.1, 160, 1900, 1.0),
    Preset("Cyberpunk Grid", "bars", 280, 1.2, 0.95, 0.55, 1.4, 0.65, 1.15, 140, 2800, 0.85),
    Preset("Galaxy Drift", "particles", 250, 0.4, 0.70, 0.45, 0.4, 0.40, 1.0, 150, 2000, 1.2),
    Preset("Warehouse Techno", "radial", 210, 1.0, 0.85, 0.50, 1.5, 0.75, 1.3, 180, 1700, 0.65),
    Preset("Pastel Dreams", "particles", 300, 0.5, 0.50, 0.70, 0.6, 0.40, 0.9, 150, 2000, 1.1),
    Preset("Red Alert", "bars", 0, 0.2, 1.00, 0.50, 1.8, 0.80, 1.3, 150, 2000, 0.7),
    Preset("Ice Cold", "radial", 195, 0.3, 0.70, 0.55, 0.8, 0.50, 1.0, 150, 2000, 1.0),
    Preset("Festival Mainstage", "bars", 330, 1.8, 1.00, 0.65, 2.0, 0.80, 1.5, 130, 2400, 0.55),
    Preset("Lo-fi Lounge", "particles", 160, 0.35, 0.60, 0.50, 0.5, 0.35, 1.0, 150, 2000, 1.25),
    Preset("Maximum Overdrive", "particles", 340, 2.5, 1.00, 0.60, 3.0, 0.90, 1.6, 140, 2200, 0.5),
]
