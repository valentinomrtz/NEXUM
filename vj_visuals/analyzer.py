"""FFT-based analysis: overall level, bass/mid/treble bands, beat/onset
detection with an adaptive threshold, and a rolling BPM estimate.

This mirrors the calibration of a Web Audio AnalyserNode (minDecibels=-90,
maxDecibels=-10) so the reactive "feel" matches the earlier browser
prototype this project evolved from.
"""
import time

import numpy as np

from .settings import VisualSettings

MIN_DB = -90.0
MAX_DB = -10.0


class AudioAnalyzer:
    def __init__(self, samplerate=44100, fft_size=2048, settings=None):
        self.samplerate = samplerate
        self.fft_size = fft_size
        self.settings = settings or VisualSettings()
        self._buffer = np.zeros(fft_size, dtype=np.float32)
        self._window = np.hanning(fft_size).astype(np.float32)

        self.level = self.bass = self.mid = self.treble = 0.0
        self.bpm = 0.0
        self.beat = False

        self._bass_history = []
        self._history_len = 43  # ~0.7s at 60fps
        self._last_beat_at = 0.0
        self._refractory_s = 0.22  # caps detection at ~270 BPM
        self._beat_timestamps = []

    def push(self, samples):
        """Feed a new mono float32 block into the rolling analysis window."""
        n = len(samples)
        if n <= 0:
            return
        if n >= self.fft_size:
            self._buffer[:] = samples[-self.fft_size:]
        else:
            self._buffer = np.roll(self._buffer, -n)
            self._buffer[-n:] = samples

    def _spectrum(self):
        buf = self._buffer * self.settings.gain
        spec = np.fft.rfft(buf * self._window)
        mag = np.abs(spec) / self.fft_size
        db = 20.0 * np.log10(mag + 1e-10)
        return np.clip((db - MIN_DB) / (MAX_DB - MIN_DB), 0.0, 1.0)

    def _band_average(self, spectrum, lo_hz, hi_hz):
        nyquist = self.samplerate / 2
        n_bins = len(spectrum)
        lo = max(0, min(n_bins - 1, int(lo_hz / nyquist * n_bins)))
        hi = max(lo + 1, min(n_bins, int(hi_hz / nyquist * n_bins)))
        return float(spectrum[lo:hi].mean())

    @staticmethod
    def _smooth(prev, nxt, factor):
        return prev + (nxt - prev) * factor

    def update(self):
        """Call once per render frame. Returns the latest analysis snapshot."""
        spectrum = self._spectrum()
        bass_mid = self.settings.bass_mid_hz
        mid_treble = self.settings.mid_treble_hz
        react = self.settings.reactivity

        level = self._band_average(spectrum, 20, 16000)
        bass = self._band_average(spectrum, 20, bass_mid)
        mid = self._band_average(spectrum, bass_mid, mid_treble)
        treble = self._band_average(spectrum, mid_treble, 16000)

        self.level = self._smooth(self.level, level, react)
        self.bass = self._smooth(self.bass, bass, react)
        self.mid = self._smooth(self.mid, mid, react)
        self.treble = self._smooth(self.treble, treble, react)

        self.beat = self._detect_beat(bass)  # unsmoothed instant value -> sharper onsets

        return {
            "level": self.level,
            "bass": self.bass,
            "mid": self.mid,
            "treble": self.treble,
            "beat": self.beat,
            "bpm": self.bpm,
            "spectrum": spectrum,
        }

    def _detect_beat(self, instant):
        hist = self._bass_history
        hist.append(instant)
        if len(hist) > self._history_len:
            hist.pop(0)
        if len(hist) < 8:
            return False

        avg = sum(hist) / len(hist)
        variance = sum((x - avg) ** 2 for x in hist) / len(hist)
        base_threshold = min(3.0, max(1.08, 1.3 + variance * 6))
        threshold = max(1.02, min(6.0, base_threshold * self.settings.beat_sensitivity))

        now = time.monotonic()
        ready = (now - self._last_beat_at) > self._refractory_s
        is_peak = instant > avg * threshold and instant > 0.12

        if is_peak and ready:
            self._last_beat_at = now
            self._register_beat(now)
            return True
        return False

    def _register_beat(self, now):
        self._beat_timestamps.append(now)
        if len(self._beat_timestamps) > 10:
            self._beat_timestamps.pop(0)
        if len(self._beat_timestamps) < 3:
            return

        intervals = sorted(
            b - a
            for a, b in zip(self._beat_timestamps, self._beat_timestamps[1:])
            if 0.2 < (b - a) < 1.5  # 40-300 BPM range
        )
        if not intervals:
            return

        median = intervals[len(intervals) // 2]
        instant_bpm = 60.0 / median
        self.bpm = instant_bpm if self.bpm == 0 else self._smooth(self.bpm, instant_bpm, 0.25)
