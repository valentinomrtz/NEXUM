"""Audio analysis tests on synthesised music with a known ground truth.

Run with `python -m pytest tests/test_audio.py` or `python tests/test_audio.py`.
"""
import math
import sys
import time
from functools import lru_cache
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nexum.audio.analyzer import Analyzer  # noqa: E402
from nexum.audio.frame import N_BANDS, N_WAVE  # noqa: E402

SR = 48000


# ---------------------------------------------------------------- the "band"
class Track:
    """A little drum machine. Patterns are 16 steps per bar, 'x' = hit."""

    def __init__(self, bpm, sr=SR, seed=1):
        self.bpm, self.sr = bpm, sr
        self.rng = np.random.default_rng(seed)
        self.parts, self.t = [], 0.0
        self.kicks, self.snares, self.hats, self.beats, self.bars = [], [], [], [], []

    def _env(self, dur, decay):
        t = np.arange(int(dur * self.sr)) / self.sr
        return t, np.exp(-t / decay)

    def _noise(self, n, lo, hi):
        f = np.fft.rfftfreq(n, 1 / self.sr)
        s = np.fft.rfft(self.rng.standard_normal(n)) * ((f > lo) & (f < hi))
        x = np.fft.irfft(s, n)
        return x / (np.abs(x).max() + 1e-9)

    def kick(self):
        t, e = self._env(0.32, 0.10)
        sweep = 2 * np.pi * np.cumsum(47 + 130 * np.exp(-t / 0.028)) / self.sr
        click = self._noise(len(t), 1000, 9000) * np.exp(-t / 0.004)
        return 0.9 * np.sin(sweep) * e * np.minimum(1, t / 0.001) + 0.25 * click

    def clap(self):
        t, e = self._env(0.25, 0.06)
        return 0.42 * self._noise(len(t), 900, 9000) * e + 0.2 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.04)

    def hat(self):
        t, e = self._env(0.08, 0.022)
        return 0.16 * self._noise(len(t), 7500, 16000) * e

    def note(self, f, dur, amp, partials):
        t = np.arange(int(dur * self.sr)) / self.sr
        x = sum(np.sin(2 * np.pi * f * k * t) / k ** 1.2 for k in range(1, partials + 1))
        return amp * x * np.minimum(1, np.minimum(t / 0.006, (dur - t) / 0.012))

    def section(self, bars, kick="x...x...x...x...", clap="....x.......x...", hat="..x...x...x...x.",
                bass="..x...x...x...x.", pad=0.10, noise=0.0, roll=False, roots=(55, 55, 65.4, 49), human=0.0):
        """Append `bars` bars; `noise` = amplitude reached by a riser."""
        sr, beat = self.sr, 60 / self.bpm
        n = int(round(bars * 4 * beat * sr))
        x, drums = np.zeros(n + sr), np.zeros(n + sr)

        def put(at, s, bus=drums):
            i = max(0, int(round(at * sr)))
            bus[i:i + len(s)] += s[:max(0, len(bus) - i)]

        duck = np.ones(n + sr)
        for b in range(bars):
            root = roots[b % len(roots)]
            self.bars.append(self.t + b * 4 * beat)
            self.beats += [self.t + (b * 4 + i) * beat for i in range(4)]
            for k in range(3):
                put(b * 4 * beat, self.note(root * 4 * (1, 1.2, 1.5)[k], 4 * beat, pad / 2, 6), x)
            for i in range(16):
                at = (b * 16 + i) * beat / 4 + human * self.rng.standard_normal()
                for pattern, snd, log in ((clap, self.clap, self.snares), (hat, self.hat, self.hats)):
                    if pattern[i] == "x":
                        put(at, snd() * self.rng.uniform(0.85, 1))
                        log.append(self.t + at)
                if bass[i] == "x":
                    put(at, self.note(root, beat / 4 * 0.9, 0.32, 5), x)
            if roll:                                   # snare roll: 8ths, then 16ths, then 32nds
                div = (2, 4, 4, 8)[min(3, b * 4 // bars)]
                for i in range(4 * div):
                    put((b * 4 + i / div) * beat, self.clap() * (0.3 + 0.7 * (b + i / 4 / div) / bars))
        for b in range(bars):
            for i in range(16):
                if kick[i] == "x":
                    at = (b * 16 + i) * beat / 4 + human * self.rng.standard_normal()
                    j, t = max(0, int(at * sr)), np.arange(int(0.2 * sr)) / sr
                    duck[j:j + len(t)] = np.minimum(duck[j:j + len(t)], 0.25 + 0.75 * t / 0.2)[:len(duck) - j]
                    self.kicks.append(self.t + at)
        x = x * duck + drums        # side-chained bass and pads
        for b in range(bars):
            for i in range(16):
                if kick[i] == "x":
                    put(self.kicks[-(kick.count("x") * (bars - b)) + kick[:i].count("x")] - self.t, self.kick(), x)
        if noise:
            x[:n] += noise * self._noise(n, 800, 15000) * np.linspace(0, 1, n) ** 1.5
        self.parts.append((self.t, x))
        self.t += n / sr
        return self

    def audio(self, peak=0.8):
        out = np.zeros(int(round((self.t + 1) * self.sr)) + self.sr, np.float32)
        for t, x in self.parts:
            i = int(round(t * self.sr))
            out[i:i + len(x)] += x[:len(out) - i]
        out = out[:int(self.t * self.sr)]
        return out / np.abs(out).max() * peak


def play(audio, sr=SR, fps=60, jitter=0.0, packet=480, analyzer=None, seed=0, start=0.0):
    """Feed audio as a sound card would; returns (analyzer, list of frames)."""
    a = analyzer or Analyzer(sr)
    rng = np.random.default_rng(seed)
    t, sent, frames, cost = 0.0, 0, [], []
    while sent + packet <= len(audio):
        dt = max(0.002, (1 / fps) * (1 + jitter * rng.standard_normal()))
        t += dt
        due = min(int(t * sr) // packet * packet, len(audio))
        c = time.thread_time()
        a.push(audio[sent:due])
        f = a.frame(start + t, dt)
        cost.append(time.thread_time() - c)
        sent = due
        f.time = t
        frames.append(f)
    a.cost = cost
    return a, frames


# ---------------------------------------------------------------- measuring
def rises(frames, name):
    v = [getattr(f, name) for f in frames]
    return np.array([frames[i].time for i in range(1, len(v)) if v[i] > v[i - 1] + 0.02])


def match(found, truth, after=0.0, early=0.02, late=0.06):
    """(recall, precision, median delay) of detected against true times."""
    found, truth = found[found > after], np.array([t for t in truth if t > after])
    d = found[:, None] - truth[None, :]
    ok = (d > -early) & (d < late)
    return ok.any(0).mean(), ok.any(1).mean() if len(found) else 0.0, float(np.median(d[ok])) if ok.any() else 9


def beat_errors(frames, beats, bpm, after):
    """Signed distance in s from the clock to the true beat grid."""
    beats, out = np.array(beats), []
    for f in frames:
        if f.time > after:
            p = (f.time - beats[0]) * bpm / 60 - f.beat_phase
            out.append(((p + 0.5) % 1 - 0.5) * 60 / bpm)
    return np.array(out)


def check_sane(frames):
    prev = None
    for f in frames:
        for k, v in vars(f).items():
            if isinstance(v, (float, np.floating)):
                assert math.isfinite(v), k
                if k not in ("time", "dt", "bpm"):
                    assert 0 <= v <= 1, (k, v)
        assert f.spectrum.shape == (N_BANDS,) and f.waveform.shape == (N_WAVE,)
        assert np.isfinite(f.spectrum).all() and np.isfinite(f.waveform).all()
        assert f.spectrum.min() >= 0 and f.spectrum.max() <= 1 and np.abs(f.waveform).max() <= 1
        if prev:
            assert f.beat_count + f.beat_phase >= prev.beat_count + prev.beat_phase, "clock ran backwards"
        prev = f


STYLES = {
    "techno 128": dict(bpm=128),
    "house 122": dict(bpm=122, bass="x..x..x.x..x..x.", human=0.003),
    "dnb 174": dict(bpm=174, kick="x.........x.....", clap="....x.......x...", hat="x.x.x.x.x.x.x.x.",
                    bass="x.....x...x.....", pad=0.06),
    "hip-hop 92": dict(bpm=92, kick="x.....x.x.......", clap="....x.......x...", hat="x.x.x.x.x.x.x.x.",
                       bass="x.....x.x.....x.", human=0.004),
    "reggaeton 95": dict(bpm=95, kick="x...x...x...x...", clap="...x..x....x..x.", hat="x.x.x.x.x.x.x.x.",
                         bass="x..x..x.x..x..x."),
    "trance 138": dict(bpm=138, bass="..x...x...x...x.", hat="xxxxxxxxxxxxxxxx"),
}


@lru_cache(None)
def run_style(name, sr=SR, fps=60, jitter=0.0, scale=1.0, bars=0):
    kw = dict(STYLES[name])
    bpm = kw.pop("bpm")
    t = Track(bpm, sr)
    t.section(bars or round(19 * bpm / 240), **kw)
    x = np.clip(t.audio() * scale, -1, 1)
    a, frames = play(x, sr, fps, jitter)
    return t, a, frames


def report(name, sr=SR, **kw):
    t, a, fr = run_style(name, sr, **kw)
    half = 9.0
    tail = [f for f in fr if f.time > half]
    bpm = np.array([f.bpm for f in tail])
    err = beat_errors(fr, t.beats, t.bpm, half)
    r = dict(bpm=float(np.abs(bpm / t.bpm - 1).max()), phase=float(np.percentile(np.abs(err), 95)),
             kick=match(rises(fr, "kick"), t.kicks, 3), snare=match(rises(fr, "snare"), t.snares, 3),
             hat=match(rises(fr, "hat"), t.hats, 3), ms=float(np.mean(a.cost) * 1e3),
             p99=float(np.percentile(a.cost, 99) * 1e3))
    # first moment from which the tempo stays right
    good = [abs(f.bpm / t.bpm - 1) < 0.01 for f in fr]
    r["lock"] = fr[len(good) - good[::-1].index(False)].time if not all(good) else 0.0
    r["bar"] = np.mean([abs(((f.time - t.bars[0]) * t.bpm / 240 - f.bar_phase + 0.5) % 1 - 0.5) < 0.1 for f in tail])
    r["bias"] = float(np.median(err))
    return r


def arrangement(bpm=128, sr=SR, build=4):
    """Groove with a one-bar fill, breakdown, build-up, drop, groove."""
    none = "." * 16
    t, at = Track(bpm, sr), {}
    t.section(12)
    at["fill"] = t.t
    t.section(1, kick=none, bass=none).section(7)
    at["break"] = t.t
    t.section(8, kick=none, bass=none, clap=none, hat=none, pad=0.25)
    at["build"] = t.t
    t.section(build, kick=none, bass=none, clap=none, hat=none, pad=0.25, noise=0.35, roll=True)
    at["drop"] = t.t
    t.section(12)
    return t, at


def drops(frames):
    return [b.time for a, b in zip(frames, frames[1:]) if b.drop > a.drop + 0.2]


# ---------------------------------------------------------------- tests
def assert_tracks(name, **kw):
    r = report(name, **kw)
    assert r["bpm"] < 0.01, (name, r)
    assert r["phase"] < 0.035, (name, r)
    assert r["lock"] < 6, (name, r)
    assert min(r["kick"][:2]) > 0.9, (name, r)
    return r


def test_techno_128():
    r = assert_tracks("techno 128")
    assert min(r["snare"][:2]) > 0.9 and r["hat"][0] > 0.9


def test_house_122():
    r = assert_tracks("house 122")
    assert min(r["snare"][:2]) > 0.9 and r["hat"][0] > 0.9


def test_dnb_174():
    r = assert_tracks("dnb 174")
    assert min(r["snare"][:2]) > 0.9 and r["bar"] > 0.8


def test_hip_hop_92():
    r = assert_tracks("hip-hop 92")
    assert min(r["snare"][:2]) > 0.9


def test_trance_138():
    assert_tracks("trance 138")


def test_reggaeton_95():
    # Its off-beat snares sit on bass notes, and those pairs do read as soft
    # kicks: only tempo, phase and recall are asked for.
    r = report("reggaeton 95")
    assert r["bpm"] < 0.01 and r["phase"] < 0.035 and r["kick"][0] > 0.9, r


def test_44100_and_96000():
    assert_tracks("techno 128", sr=44100)
    assert_tracks("house 122", sr=96000, bars=8)


def test_quiet_and_clipped():
    assert_tracks("techno 128", scale=0.004)           # -48 dB
    assert_tracks("techno 128", scale=2.5)             # 6 dB over
    r = report("techno 128", scale=5.0)                # 12 dB over: a mess, but still
    assert r["bpm"] < 0.01 and r["phase"] < 0.035 and r["kick"][0] > 0.9, r
    loud, quiet = run_style("techno 128")[2], run_style("techno 128", scale=0.004)[2]
    for name in ("level", "bass", "high", "energy"):   # auto gain: same picture
        a, b = (np.mean([getattr(f, name) for f in fr[600:]]) for fr in (loud, quiet))
        assert abs(a - b) < 0.05, (name, a, b)


def test_frame_rates():
    for fps, jitter in ((30, 0.0), (120, 0.0), (60, 0.5)):
        assert_tracks("house 122", fps=fps, jitter=jitter)
        check_sane(run_style("house 122", fps=fps, jitter=jitter)[2])


def test_envelopes_and_spectrum():
    fr = run_style("techno 128")[2][600:]
    check_sane(fr)
    bass = np.array([f.bass for f in fr])
    assert bass.max() > 0.85 and bass.min() < 0.5      # pumps with the kick
    assert 0.25 < np.mean([f.spectrum.mean() for f in fr]) < 0.75
    assert max(f.spectrum.max() for f in fr) > 0.9
    for name, ms in (("kick", 180), ("snare", 200), ("hat", 90)):
        v = np.array([getattr(f, name) for f in fr])
        assert v.max() > 0.95, name
        i = int(np.argmax(v))
        later = [getattr(f, name) for f in fr[i:] if f.time - fr[i].time >= ms / 1000][0]
        assert later < 0.2 * v[i], (name, later)


def test_tempo_changes():
    for first, second in ((124, 140), (128, 174), (174, 95)):
        t = Track(first).section(8)
        cut = t.t
        t.section(0)
        t.bpm = second
        t.beats = []
        t.section(round(14 * second / 240) + 1)
        a, fr = play(t.audio())
        before = [f.bpm for f in fr if cut - 4 < f.time < cut]
        assert max(abs(b / first - 1) for b in before) < 0.01
        settled = cut + 9
        after = [f.bpm for f in fr if f.time > settled]
        assert max(abs(b / second - 1) for b in after) < 0.01, (first, second, after[0])
        err = beat_errors(fr, t.beats, second, settled)
        assert np.percentile(np.abs(err), 95) < 0.035, (first, second)
        check_sane(fr)


def test_pitch_fader_ride():
    """128 speeded up by 4 % within 10 s: the beat must hold on."""
    x = Track(128).section(18).audio()
    n = np.arange(len(x))
    at = np.cumsum(1 + 0.04 * np.clip((n / SR - 10) / 10, 0, 1))   # source sample heard at n
    y = np.interp(at, n, x, right=0)[:int(len(x) / 1.04)]
    a, fr = play(y.astype(np.float32))
    for f in fr:
        if f.time > 8:
            late = at[min(int(f.time * SR), len(at) - 1)] / SR * 128 / 60 - f.beat_phase
            assert abs((late + 0.5) % 1 - 0.5) * 60 / 128 < 0.035, (f.time, late)
    assert abs(fr[-1].bpm / (128 * 1.04) - 1) < 0.01


def test_breakdown_build_drop():
    for bpm in (128, 174):
        t, at = arrangement(bpm)
        a, fr = play(t.audio())
        check_sane(fr)
        found = drops(fr)
        assert len(found) == 1 and abs(found[0] - at["drop"]) < 0.15, (bpm, found, at)
        err = beat_errors(fr, t.beats, bpm, 8)         # coasts through it all
        assert np.abs(err).max() < 0.035, (bpm, np.abs(err).max())

        def mean(name, lo, hi):
            return np.mean([getattr(f, name) for f in fr if lo < f.time < hi])

        assert mean("buildup", at["drop"] - 3, at["drop"]) > 0.7
        assert mean("buildup", 5, at["build"] - 0.1) < 0.08
        assert mean("buildup", at["drop"] + 1, t.t) < 0.05
        assert mean("energy", at["build"] - 4, at["build"]) < 0.55 < 0.7 < mean("energy", 8, at["fill"])
        # The phrase restarts on the drop.
        f = next(f for f in fr if f.time > at["drop"] + 0.2)
        assert f.phrase_phase < 1 / 32 and f.bar_phase < 0.25, f.phrase_phase


def test_no_drop_in_ordinary_music():
    for name in STYLES:
        assert not drops(run_style(name)[2]), name


def test_silence():
    a, fr = play(np.zeros(SR * 3, np.float32))
    check_sane(fr)
    assert not any(f.signal for f in fr) and fr[-1].spectrum.max() == 0 and fr[-1].level == 0
    # Music, then the device falls quiet, then stops delivering altogether.
    x = np.concatenate([Track(128).section(6).audio(), np.zeros(SR * 4, np.float32)])
    a, fr = play(x)
    assert fr[600].signal and not fr[-1].signal
    for f in (fr[-1], a.frame(100.0, 1 / 60)):
        assert max(f.level, f.bass, f.high, f.kick, f.spectrum.max()) < 0.02
        assert np.abs(f.waveform).max() < 0.02
    a, fr = play(Track(128).section(6).audio())
    t = fr[-1].time
    more = [a.frame(t + i / 60, 1 / 60) for i in range(1, 240)]
    check_sane(fr + more)
    assert not more[-1].signal and more[-1].level < 0.02 and more[-1].spectrum.max() < 0.02


def test_garbage_input():
    a = Analyzer(SR)
    rng = np.random.default_rng(0)
    frames = []
    for i in range(400):
        x = rng.standard_normal(rng.integers(0, 4000)) * 10.0 ** rng.integers(-6, 3)
        if i % 7 == 0 and len(x):
            x[0] = np.nan
            x[-1] = np.inf
        a.push(x)
        frames.append(a.frame(i / 60, 1 / 60))
    check_sane(frames)
    a.push(np.zeros((0,)))
    a.push(np.ones(SR * 30, np.float32))               # half a minute at once
    check_sane([a.frame(500.0, 0.016)])


def test_manual_controls():
    # Tapping along to silence sets tempo and phase.
    a = Analyzer(SR)
    period = 60 / 126
    next_tap, t = 0.5, 0.0
    while t < 5:
        t += 1 / 60
        f = a.frame(t, 1 / 60)
        if t >= next_tap:
            a.tap()
            next_tap += period
    assert abs(f.bpm / 126 - 1) < 0.01
    d = ((t - 0.5) / period - f.beat_phase + 0.5) % 1 - 0.5
    assert abs(d) * period < 0.05, d
    # resync: bar and phrase start here.
    a.resync()
    f = a.frame(t + 1e-4, 1e-4)
    assert min(f.phrase_phase, 1 - f.phrase_phase) < 1 / 64
    # lock_bpm holds whatever is playing; None lets go.
    a.lock_bpm(100)
    x = Track(128).section(14).audio()
    a, fr = play(x[:SR * 6], analyzer=a, start=t)
    assert fr[-1].bpm == 100
    a.lock_bpm(None)
    a.tempo.hint = None
    a, fr = play(x[SR * 6:], analyzer=a, start=t + 6)
    assert abs(fr[-1].bpm / 128 - 1) < 0.01
    # nudge moves the clock without a jump.
    n = Analyzer(SR)
    n.nudge(40)
    _, fr = play(x, analyzer=n)
    check_sane(fr)
    err = beat_errors(fr, [0.0], 128, 12)
    assert abs(np.median(err) + 0.040) < 0.012, np.median(err)


class FakeWasapi:
    """Stands in for soundcard, behaving like its Windows backend: silent
    devices return zeros after 40 ms, failures are RuntimeErrors with a code."""

    class Mic:
        isloopback, channels = True, 4

        def __init__(self, id, name):
            self.id, self.name, self.level, self.fail = id, name, 0.0, None

        def recorder(self, samplerate, channels, blocksize):
            if self.fail:
                raise RuntimeError(self.fail)
            return self

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def record(self, numframes=None):
            time.sleep(0.01 if self.level else 0.04)
            if self.fail:
                raise RuntimeError(self.fail)
            x = np.zeros((480 if self.level else 1920, 4), np.float32)
            x[:, :2] = self.level
            x[:, 2:] = 0.9                             # the headphone cue
            return x if self.level else x * 0

    def __init__(self):
        self.mics = [self.Mic(i, n) for i, n in (("a", "Speakers"), ("b", "DDJ-400"), ("c", "Projector"))]

    def default_speaker(self):
        return self.mics[0]

    def default_microphone(self):
        raise RuntimeError("Error 0x80070490")         # no microphone at all

    def all_microphones(self, include_loopback):
        return list(self.mics)


def test_auto_source():
    """The device-following logic, without any sound card."""
    from nexum.audio import capture
    fake = FakeWasapi()
    pc, ddj, projector = fake.mics
    saved = {k: getattr(capture, k) for k in ("_sc", "SILENT_FOR", "PROBE_TIME", "_AUTO_WAIT", "REOPEN_EVERY")}
    capture._sc, capture.SILENT_FOR, capture.PROBE_TIME = (lambda: fake), 0.4, 0.1
    capture._AUTO_WAIT, capture.REOPEN_EVERY = (0.1, 0.2), 0.2
    a = capture.AudioInput()

    def until(condition, what, limit=8):
        end = time.time() + limit
        while not condition():
            assert time.time() < end, (what, a.status, a.current)
            time.sleep(0.02)

    def on(mic):
        return lambda: a.current and a.current.id == mic.id and mic.name in a.status

    try:
        assert [s.is_default for s in a.sources()] == [True, False, False]
        projector.fail = "Error 0x8889000a"            # held in exclusive mode
        a.open()
        until(lambda: "Projector" in a.status, "reports the locked device")
        ddj.level = 0.3
        until(on(ddj), "finds the controller")
        a.read()
        time.sleep(0.2)
        x = a.read()
        assert len(x) and np.allclose(x, 0.3), "the cue channels leaked in"
        pc.level = 0.5                                 # louder, but no reason to leave
        time.sleep(1.0)
        assert on(ddj)()
        ddj.level = 0.0
        until(on(pc), "follows the music")
        ddj.level, pc.fail = 0.2, "Error 0x88890004"   # unplugged
        until(on(ddj), "survives an unplugged device")
        fake.mics.clear()
        ddj.fail = "Error 0x88890004"
        until(lambda: a.current is None, "survives having no device")
        ddj.fail = None
        fake.mics.append(ddj)
        until(on(ddj), "comes back")
        a.open("b")
        until(on(ddj), "manual choice")
        t = time.time()
        a.close()
        assert time.time() - t < 1.5 and a.current is None and len(a.read()) == 0
    finally:
        a.close()
        for k, v in saved.items():
            setattr(capture, k, v)


def test_busy_source():
    """The chosen device is held in exclusive mode (Traktor on its own sound card):
    no dead error, listen elsewhere meanwhile, and take the device once it is free."""
    from nexum.audio import capture
    fake = FakeWasapi()
    pc, ddj, projector = fake.mics
    saved = {k: getattr(capture, k) for k in ("_sc", "SILENT_FOR", "PROBE_TIME", "_AUTO_WAIT", "REOPEN_EVERY", "BUSY_RETRY")}
    capture._sc, capture.SILENT_FOR, capture.PROBE_TIME = (lambda: fake), 0.4, 0.1
    capture._AUTO_WAIT, capture.REOPEN_EVERY, capture.BUSY_RETRY = (0.1, 0.2), 0.2, 0.3
    a = capture.AudioInput()

    def until(condition, what, limit=8):
        end = time.time() + limit
        while not condition():
            assert time.time() < end, (what, a.status, a.current, a.busy)
            time.sleep(0.02)

    try:
        ddj.fail, pc.level = "Error 0x8889000a", 0.5
        a.open("b")
        until(lambda: a.busy and a.busy.id == "b", "marks the device busy")
        until(lambda: a.current and a.current.id == "a", "listens to another output meanwhile")
        assert "DDJ-400" in a.status and "Speakers" in a.status, a.status
        time.sleep(0.2)
        a.read()
        time.sleep(0.2)
        assert np.allclose(a.read(), 0.5), "the stand-in is not heard"
        ddj.fail, ddj.level = None, 0.2                  # the DJ software lets go
        t = time.time()
        until(lambda: a.current and a.current.id == "b" and a.busy is None, "takes the device once free")
        assert time.time() - t < 5
        a.read()
        time.sleep(0.2)
        assert np.allclose(a.read(), 0.2), "still hearing the stand-in"
        ddj.fail = "Error 0x8889000a"                    # taken again mid-show (and unplugged)
        until(lambda: a.busy and a.current and a.current.id == "a", "falls back again")
        pc.level = 0.0                                   # nothing else plays: busy, no error, say so
        until(lambda: a.busy and "using" not in a.status, "says nothing is heard")
        ddj.fail = None
        until(lambda: a.current and a.current.id == "b", "recovers from nothing")
        # Auto mode tells which device is busy when nothing is heard
        ddj.fail, ddj.level = "Error 0x8889000a", 0.0
        a.open()
        until(lambda: a.busy and a.busy.id == "b", "auto reports the busy device")
    finally:
        a.close()
        for k, v in saved.items():
            setattr(capture, k, v)


def test_cpu():
    for name in ("techno 128", "dnb 174"):
        cost = np.array(run_style(name)[1].cost) * 1e3
        print(f"{name}: mean {cost.mean():.2f} ms, p99 {np.percentile(cost, 99):.2f} ms per frame")
        assert cost.mean() < 1.5                       # generous: CI machines are shared


if __name__ == "__main__":
    began = time.time()
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            t0 = time.time()
            try:
                fn()
                print(f"ok    {name}  ({time.time() - t0:.1f} s)")
            except AssertionError as exc:
                failed += 1
                print(f"FAIL  {name}: {exc}")
    print(f"\n{failed} failed, {time.time() - began:.0f} s\n")
    print("style          bpm err  beat err p95   kick R/P     snare R/P    hat R/P     locked  cpu")
    for name in STYLES:
        r = report(name)
        print(f"{name:13s} {r['bpm'] * 100:6.2f} % {r['phase'] * 1e3:8.1f} ms   "
              + "   ".join(f"{r[k][0]:.2f}/{r[k][1]:.2f}" for k in ("kick", "snare", "hat"))
              + f"  {r['lock']:5.1f} s  {r['ms']:.2f} ms")
    sys.exit(bool(failed))
