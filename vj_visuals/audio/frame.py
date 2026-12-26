"""The one audio data structure the rest of the program consumes."""
from dataclasses import dataclass, field

import numpy as np

N_BANDS = 128      # log-spaced spectrum bands, 30 Hz .. 16 kHz
N_WAVE = 512       # waveform samples
HISTORY = 256      # rows of spectrum history kept on the GPU


@dataclass
class AudioFrame:
    """Snapshot of the music for one rendered frame.

    Everything is auto-gained, so 0..1 means "quiet..loud for this track", not
    absolute volume. Envelopes (`bass`, `mid`...) are smooth; hits (`kick`,
    `snare`...) jump to ~1 on the transient and decay.
    """

    time: float = 0.0
    dt: float = 1 / 60

    # Smooth band envelopes, 0..1
    level: float = 0.0
    bass: float = 0.0
    lowmid: float = 0.0
    mid: float = 0.0
    high: float = 0.0

    # Transient envelopes, 1 on the hit then decaying to 0
    kick: float = 0.0
    snare: float = 0.0
    hat: float = 0.0
    drop: float = 0.0      # 1 when a drop lands, decays over ~4 s

    # Musical time. Phases run 0..1 and are locked to the detected tempo.
    bpm: float = 120.0
    beat: bool = False     # True only on the frame a beat lands
    beat_phase: float = 0.0
    bar_phase: float = 0.0     # 4 beats
    phrase_phase: float = 0.0  # 16 bars
    beat_count: int = 0

    # Slow structure, 0..1
    energy: float = 0.0    # ~6 s average intensity: breakdown vs. peak time
    buildup: float = 0.0   # rises while a build-up is happening

    signal: bool = False   # is there any audio at all?
    spectrum: np.ndarray = field(default_factory=lambda: np.zeros(N_BANDS, np.float32))
    waveform: np.ndarray = field(default_factory=lambda: np.zeros(N_WAVE, np.float32))
