"""End-to-end check: play a beat on the default output and expect to hear it."""
import threading
import time

import numpy as np

from .analyzer import Analyzer
from .capture import AudioInput, Meters, _Com, _sc

BPM, SR = 126, 48000


def beat(seconds):
    t = np.arange(int(seconds * SR)) / SR
    since = (t * BPM / 60 % 1) * 60 / BPM
    off = ((t * BPM / 60 + 0.5) % 1) * 60 / BPM
    noise = np.diff(np.random.default_rng(1).standard_normal(len(t)), prepend=0)
    kick = np.sin(2 * np.pi * (48 * since + 6 * (1 - np.exp(-since * 30)))) * np.exp(-since * 9)
    return (0.6 * kick + 0.08 * noise * np.exp(-off * 40) + 0.08 * np.sin(2 * np.pi * 330 * t)).astype("f4")


def _play(data, errors):
    try:
        with _Com():
            _sc().default_speaker().play(data, SR)
    except Exception as exc:
        errors.append(f"cannot play: {exc!r}")


def _listen(audio, seconds):
    ana, kicks, last = Analyzer(audio.samplerate), 0, 0.0
    start = prev = time.perf_counter()
    peak, frame = 0.0, None
    while (now := time.perf_counter()) - start < seconds:
        ana.push(audio.read())
        frame = ana.frame(now - start, max(1e-3, now - prev))
        prev = now
        kicks += frame.kick > 0.6 and frame.kick > last + 0.2
        last, peak = frame.kick, max(peak, audio.rms)
        time.sleep(1 / 60)
    return frame, kicks, peak


def run():
    """(ok, report)"""
    lines, errors = [], []
    threading.Thread(target=_play, args=(beat(32), errors), daemon=True).start()
    meters, audio = Meters(), AudioInput()
    audio.open()
    f, kicks, peak = _listen(audio, 15)
    picked = audio.current
    lines.append(f"auto: {audio.status} | bpm {f.bpm:.1f} | kicks {kicks} | rms {peak:.4f}")
    lines += [f"  {s} default={s.is_default} level={v} {meters.problem(s) or ''}" for s, v in meters.items]
    loud = [s for s, v in meters.items if v and v > 1e-3]
    ok = bool(picked and f.signal and abs(f.bpm - BPM) < 2 and kicks >= 15 and loud and not meters.error)
    if picked:
        audio.open(picked.id)                 # the same device, chosen by hand
        f, kicks, peak = _listen(audio, 6)
        lines.append(f"manual: {audio.status} | kicks {kicks} | rms {peak:.4f}")
        ok = ok and peak > 1e-3 and kicks >= 5
    audio.close()
    meters.close()
    return ok and not errors, "\n".join(lines + errors + [meters.error])
