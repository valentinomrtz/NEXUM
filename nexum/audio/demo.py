"""A deterministic fake techno track, as AudioFrames.

Used by the headless renderer, the tests, and the app's demo mode, so scenes
can be developed and judged without a sound card.

Structure (loops every 64 bars worth of time compressed to 32 s):
    0-8 s groove, 8-14 s breakdown, 14-18 s build-up, 18-32 s drop / peak.
"""
import math

import numpy as np

from .frame import N_BANDS, N_WAVE, AudioFrame


def _smoothstep(a, b, x):
    x = min(1.0, max(0.0, (x - a) / (b - a)))
    return x * x * (3 - 2 * x)


class DemoTrack:
    LOOP = 32.0

    def __init__(self, bpm=128.0):
        self.bpm = bpm
        self._last_beat = -1
        self._x = np.linspace(0, 1, N_BANDS, dtype=np.float32)

    def frame(self, t, dt=1 / 60):
        beats = t * self.bpm / 60.0
        beat_i = int(beats)
        bp = beats - beat_i
        s = t % self.LOOP

        brk = _smoothstep(7.6, 8.2, s) * (1 - _smoothstep(17.9, 18.0, s))
        build = _smoothstep(13.5, 17.9, s) * (1 - _smoothstep(17.95, 18.0, s))
        peak = _smoothstep(17.95, 18.0, s) * (1 - _smoothstep(31.0, 32.0, s))
        drop = math.exp(-(s - 18.0) / 1.6) if s >= 18.0 else 0.0

        kick = math.exp(-bp * 5.5) * (1 - brk)
        if build > 0.05:  # snare roll that doubles up
            div = 2 if build < 0.5 else 4
            rp = (beats * div) % 1.0
            snare = math.exp(-rp * 4.0) * (0.3 + 0.7 * build)
        else:
            snare = math.exp(-((beats + 1) % 2.0) * 5.0) * (1 - brk) * 0.9
        hat = math.exp(-((beats + 0.5) % 1.0) * 7.0) * (1 - 0.7 * brk)

        energy = 0.55 * (1 - brk) + 0.2 * brk + 0.25 * build + 0.4 * peak
        lfo = 0.5 + 0.5 * math.sin(t * 0.9)
        bass = min(1.0, (0.25 + 0.65 * kick + 0.2 * (1 - bp)) * (1 - 0.75 * brk))
        lowmid = min(1.0, 0.3 + 0.3 * lfo + 0.25 * kick)
        mid = min(1.0, 0.3 + 0.35 * (0.5 + 0.5 * math.sin(t * 2.3)) + 0.3 * snare + 0.2 * brk)
        high = min(1.0, 0.18 + 0.6 * hat + 0.4 * build)
        level = min(1.0, 0.45 * bass + 0.3 * mid + 0.25 * high + 0.15 * peak)

        x = self._x
        spec = (
            bass * np.exp(-((x - 0.10) / 0.09) ** 2)
            + lowmid * 0.75 * np.exp(-((x - 0.30 - 0.05 * math.sin(t)) / 0.07) ** 2)
            + mid * 0.8 * np.exp(-((x - 0.52 - 0.10 * math.sin(t * 0.7)) / 0.08) ** 2)
            + high * 0.8 * np.exp(-((x - 0.84) / 0.12) ** 2)
        )
        ripple = 0.75 + 0.25 * np.sin(x * 90 + t * 7) * np.sin(x * 37 - t * 5)
        spec = np.clip(spec * ripple + 0.04, 0, 1).astype(np.float32)

        w = np.linspace(0, 1, N_WAVE, dtype=np.float32)
        wave = (
            bass * 0.6 * np.sin(2 * np.pi * (2 * w + t * 1.7))
            + mid * 0.25 * np.sin(2 * np.pi * (9 * w + t * 3.1))
            + high * 0.15 * np.sin(2 * np.pi * (41 * w + t * 7.0))
        ).astype(np.float32)

        beat = beat_i != self._last_beat
        self._last_beat = beat_i
        return AudioFrame(
            time=t, dt=dt, level=level, bass=bass, lowmid=lowmid, mid=mid, high=high,
            kick=kick, snare=min(1.0, snare), hat=hat, drop=min(1.0, drop),
            bpm=self.bpm, beat=beat, beat_phase=bp, bar_phase=(beats / 4) % 1.0,
            phrase_phase=(beats / 64) % 1.0, beat_count=beat_i,
            energy=min(1.0, energy), buildup=build, signal=True,
            spectrum=spec, waveform=wave,
        )
