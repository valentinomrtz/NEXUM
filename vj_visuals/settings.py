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
    Preset("Deep Bass Ocean", "metaballs", 200, 0.4, 0.80, 0.45, 0.6, 0.50, 1.4, 200, 1800, 0.7),
    Preset("Strobe Riot", "mosaic", 0, 2.5, 1.00, 0.65, 2.2, 0.85, 1.3, 120, 2500, 0.6),
    Preset("Chill Wave", "thermal", 190, 0.3, 0.60, 0.50, 0.5, 0.35, 1.0, 150, 2000, 1.3),
    Preset("Rainbow Storm", "kaleidoscope", 0, 2.0, 1.00, 0.60, 1.2, 0.65, 1.1, 150, 2000, 0.9),
    Preset("Monochrome Pulse", "ferrofluid", 0, 0.0, 0.00, 0.70, 1.0, 0.55, 1.0, 150, 2000, 1.0),
    Preset("Bass Cannon", "metaballs", 15, 0.8, 0.90, 0.55, 2.5, 0.70, 1.6, 250, 1500, 0.6),
    Preset("Treble Sparkle", "halftone", 180, 1.6, 0.85, 0.65, 1.3, 0.60, 1.2, 100, 3500, 1.1),
    Preset("Slow Motion Trance", "thermal", 260, 0.5, 0.75, 0.50, 0.35, 0.30, 1.0, 150, 2000, 1.4),
    Preset("Acid Rave", "kaleidoscope", 100, 3.0, 1.00, 0.60, 2.8, 0.90, 1.4, 130, 2200, 0.55),
    Preset("Sunset Groove", "radial", 25, 0.6, 0.80, 0.55, 1.0, 0.50, 1.1, 160, 1900, 1.0),
    Preset("Cyberpunk Grid", "mosaic", 280, 1.2, 0.95, 0.55, 1.4, 0.65, 1.15, 140, 2800, 0.85),
    Preset("Galaxy Drift", "particles", 250, 0.4, 0.70, 0.45, 0.4, 0.40, 1.0, 150, 2000, 1.2),
    Preset("Warehouse Techno", "ferrofluid", 210, 1.0, 0.85, 0.50, 1.5, 0.75, 1.3, 180, 1700, 0.65),
    Preset("Pastel Dreams", "halftone", 300, 0.5, 0.50, 0.70, 0.6, 0.40, 0.9, 150, 2000, 1.1),
    Preset("Red Alert", "mosaic", 0, 0.2, 1.00, 0.50, 1.8, 0.80, 1.3, 150, 2000, 0.7),
    Preset("Ice Cold", "metaballs", 195, 0.3, 0.70, 0.55, 0.8, 0.50, 1.0, 150, 2000, 1.0),
    Preset("Festival Mainstage", "kaleidoscope", 330, 1.8, 1.00, 0.65, 2.0, 0.80, 1.5, 130, 2400, 0.55),
    Preset("Lo-fi Lounge", "halftone", 160, 0.35, 0.60, 0.50, 0.5, 0.35, 1.0, 150, 2000, 1.25),
    Preset("Maximum Overdrive", "ferrofluid", 340, 2.5, 1.00, 0.60, 3.0, 0.90, 1.6, 140, 2200, 0.5),
    Preset("Midnight Drive", "bars", 230, 0.4, 0.70, 0.40, 0.7, 0.40, 1.0, 150, 2000, 1.1),
    Preset("Solar Flare", "bars", 40, 1.5, 1.00, 0.65, 1.6, 0.70, 1.3, 140, 2600, 0.7),
    Preset("Vaporwave", "bars", 290, 0.6, 0.70, 0.55, 0.8, 0.45, 1.0, 150, 2000, 1.0),
    Preset("Crystal Cave", "particles", 200, 0.5, 0.65, 0.55, 0.6, 0.40, 1.0, 150, 2200, 1.0),
    Preset("Firefly Swarm", "particles", 90, 0.9, 0.80, 0.60, 1.4, 0.55, 1.1, 150, 2000, 0.9),
    Preset("Nebula Bloom", "metaballs", 280, 0.5, 0.85, 0.50, 0.9, 0.50, 1.15, 170, 1900, 0.85),
    Preset("Broken Glass", "mosaic", 190, 1.5, 0.90, 0.55, 1.6, 0.75, 1.25, 140, 2600, 0.65),
    Preset("Aurora Borealis", "thermal", 150, 0.35, 0.85, 0.50, 0.5, 0.35, 1.05, 150, 2000, 1.1),
    Preset("Magma Core", "thermal", 10, 0.6, 0.95, 0.55, 1.1, 0.60, 1.3, 160, 1800, 0.75),
    Preset("Prism Break", "kaleidoscope", 60, 1.3, 0.95, 0.55, 1.1, 0.55, 1.1, 150, 2000, 0.9),
    Preset("Mercury Drop", "ferrofluid", 210, 0.5, 0.70, 0.50, 1.2, 0.60, 1.2, 160, 1900, 0.8),
    Preset("Pixel Rain", "halftone", 170, 0.8, 0.75, 0.55, 0.9, 0.50, 1.1, 150, 2100, 1.0),
    Preset("Zen Garden", "radial", 140, 0.25, 0.50, 0.50, 0.4, 0.30, 0.95, 150, 2000, 1.3),
    Preset("Retro Grid", "radial", 310, 1.1, 0.90, 0.55, 1.3, 0.65, 1.2, 140, 2300, 0.75),
    Preset("Blackout", "radial", 0, 0.1, 0.00, 0.60, 1.0, 0.60, 1.2, 150, 2000, 0.7),
    Preset("Cymatics", "sand", 195, 0.5, 0.60, 0.60, 1.0, 0.50, 1.1, 150, 2000, 0.9),
    Preset("Sound Bath", "sand", 270, 0.2, 0.45, 0.55, 0.6, 0.25, 0.9, 150, 2000, 1.3),
    Preset("Resonance", "sand", 45, 0.8, 0.70, 0.65, 1.3, 0.80, 1.3, 140, 2400, 0.7),
    Preset("Grain Storm", "sand", 350, 1.4, 0.85, 0.65, 1.8, 0.90, 1.5, 130, 2600, 0.55),
]
