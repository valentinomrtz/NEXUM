"""Curated colour palettes. Each has 5 sRGB colours, given to shaders in
linear light as u_pal[0..4]:
    0 background / shadow, 1 primary, 2 secondary, 3 accent, 4 highlight."""
import numpy as np

PALETTES = {
    "Ultraviolet": ("#07040f", "#5b21ff", "#c81dff", "#ff3d8b", "#ffe3f5"),
    "Ember":       ("#0a0402", "#ff3b0a", "#ff8a1f", "#ffc857", "#fff1d6"),
    "Abyss":       ("#01070d", "#0069c0", "#00c2d1", "#5cffd0", "#e6fffb"),
    "Mercury":     ("#060708", "#5d6b7a", "#a9b7c6", "#dfe8f0", "#ffffff"),
    "Acid":        ("#040702", "#5dff00", "#c6ff00", "#00ffa2", "#f6ffe0"),
    "Crimson":     ("#080103", "#8a0017", "#ff0033", "#ff6a5c", "#ffe5e0"),
    "Aurora":      ("#020a10", "#00b88a", "#3d7bff", "#b04dff", "#e2fff4"),
    "Gold Noir":   ("#070502", "#8c5a14", "#d9a441", "#ffdf94", "#fff8e6"),
    "Neon Tokyo":  ("#05030e", "#ff0a78", "#00e1ff", "#7a2bff", "#f3f0ff"),
    "Sunset":      ("#0b0412", "#ff4e50", "#fc913a", "#8e3bff", "#ffe9c9"),
    "Ice":         ("#02060c", "#2e7dff", "#8ed1ff", "#d6f1ff", "#ffffff"),
    "Toxic Rose":  ("#080208", "#ff2e93", "#ff8fb8", "#4dffdb", "#fff0f7"),
    "Emerald":     ("#010805", "#007a4d", "#00d977", "#f2d16b", "#effff6"),
    "Monochrome":  ("#030303", "#555555", "#9a9a9a", "#d8d8d8", "#ffffff"),
}
DEFAULT = "Ultraviolet"


def _hex_linear(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float32) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear(name):
    """(5,4) float32 array in linear light, alpha 1."""
    rgb = np.stack([_hex_linear(h) for h in PALETTES[name]])
    return np.concatenate([rgb, np.ones((5, 1))], axis=1).astype(np.float32)
