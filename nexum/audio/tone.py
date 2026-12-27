"""How strongly the visuals react to each part of the music."""
from dataclasses import dataclass

import numpy as np

from .frame import N_BANDS

_HZ = np.geomspace(30, 16000, N_BANDS)


def _boost(x, g):
    """Gain that keeps 0..1: linear below 1, and above it lifts without clipping."""
    return x * g if g <= 1 else 1 - (1 - np.clip(x, 0, 1)) ** g


@dataclass
class Tone:
    """Sensitivities: 1 = normal, 0 = ignore, 3 = maximum."""
    overall: float = 1.0
    bass: float = 1.0
    mid: float = 1.0
    high: float = 1.0

    def apply(self, f):
        lo, mi, hi = (g * self.overall for g in (self.bass, self.mid, self.high))
        if lo == mi == hi == 1:
            return f
        f.bass, f.kick = float(_boost(f.bass, lo)), float(_boost(f.kick, lo))
        f.lowmid, f.mid = float(_boost(f.lowmid, mi)), float(_boost(f.mid, mi))
        f.snare = float(_boost(f.snare, mi))
        f.high, f.hat = float(_boost(f.high, hi)), float(_boost(f.hat, hi))
        f.level = float(_boost(f.level, (lo + mi + hi) / 3))
        # crossfade between the three regions around 200 Hz and 3 kHz
        gain = np.interp(np.log(_HZ), np.log([120, 320, 2000, 5000]), [lo, mi, mi, hi])
        f.spectrum = np.where(
            gain <= 1, f.spectrum * gain, 1 - (1 - np.clip(f.spectrum, 0, 1)) ** np.maximum(gain, 1)).astype(np.float32)
        return f
