"""Turns raw samples into an AudioFrame: spectrum, hits, tempo, structure.

    a = Analyzer(samplerate)
    a.push(samples)          # whatever the sound card delivered
    frame = a.frame(now, dt) # once per rendered frame, at any frame rate

Detection runs on a fixed hop (~5.3 ms) inside `frame`, so the results do not
depend on the frame rate. Three clocks are involved: *stream* time (samples
received), *wall* time (`now`), and the beat clock, which free-runs on wall
time and is only ever steered, never set back.
"""
import math

import numpy as np

from .frame import N_BANDS, N_WAVE, AudioFrame

HOP_S = 256 / 48000
F_LO, F_HI = 30.0, 16000.0
GATE = 1e-4                    # RMS below this (-80 dBFS) is silence
TONAL = 76                     # spectrum bands up to ~1.2 kHz

# Detection bands: (low Hz, high Hz, window: 0 long / 1 short)
_DET = [(35, 115, 0), (180, 420, 0), (1000, 2200, 1), (2200, 4500, 1), (4500, 8000, 1), (8000, 16000, 1)]
LOW, BODY, MID, PRES, AIR, HAT = range(6)
# Smooth envelopes: bass, lowmid, mid, high
_ENV = [(30, 140), (140, 500), (500, 3000), (3000, 16000)]
# Bands this far under the loudest one count as absent (amplitude ratios).
_DET_FLOOR = np.array([0.10, 0.05, 0.015, 0.012, 0.010, 0.008])
_ENV_FLOOR = np.array([0.15, 0.10, 0.05, 0.03])
# From a sound's first sample to its peak in the detection functions.
ONSET_DELAY = 0.034


def _asym_window(n, tail):
    """Hann whose peak sits `tail` samples from the end: the frequency
    resolution of a long window with a fraction of its latency."""
    rise = n - tail
    w = np.concatenate([0.5 - 0.5 * np.cos(np.pi * np.arange(rise) / rise),
                        0.5 + 0.5 * np.cos(np.pi * np.arange(tail) / tail)])
    return (w / w.sum() * 2).astype(np.float32)


def _wrap(x):
    """To the nearest-beat interval -0.5..0.5."""
    return (x + 0.5) % 1.0 - 0.5


def _pow2(x):
    return 1 << round(math.log2(x))


class _Ring:
    """History that can always be viewed as one contiguous array."""

    def __init__(self, size, dtype=np.float32):
        self.size, self.pos = size, size
        self.buf = np.zeros(size * 3, dtype)

    def push(self, x):
        x = x[-self.size:]
        if self.pos + len(x) > len(self.buf):
            self.buf[:self.size] = self.buf[self.pos - self.size:self.pos]
            self.pos = self.size
        self.buf[self.pos:self.pos + len(x)] = x
        self.pos += len(x)

    def last(self, n, skip=0):
        return self.buf[self.pos - skip - n:self.pos - skip]


class _Hit:
    """Onset picker with a threshold that follows the track's own hits."""

    def __init__(self, floor, ratio, refractory, decay, rate):
        self.floor, self.ratio, self.refractory = floor, ratio, refractory / HOP_S
        self.tau = decay
        self.forget = math.exp(-1 / (6.0 * rate))   # threshold memory: 6 s
        self.peak, self.since, self.armed, self.value = 0.0, 1e9, True, 0.0

    def scan(self, scores, sensitivity):
        """Go through new hops; True if one of them is a hit."""
        hit = False
        for score in scores.tolist():
            self.peak = max(self.peak * self.forget, min(score, self.peak * 1.5 + 0.2))
            thr = max(self.floor, self.ratio * self.peak) / sensitivity
            self.since += 1
            if score < 0.5 * thr:
                self.armed = True
            if self.armed and score > thr and self.since > self.refractory:
                self.armed, self.since, self.value, hit = False, 0, 1.0, True
        return hit

    def relative(self, scores):
        return np.minimum(1, scores / max(self.peak, 2 * self.floor))


class Tempo:
    """BPM from the autocorrelation of the onset history; phase by folding."""

    SPAN = 9.0

    def __init__(self, rate):
        self.rate = rate
        n = int(self.SPAN * rate)
        self.flux, self.hits = _Ring(n), _Ring(n)      # everything / kick+snare only
        self.n = n
        age = np.arange(n)[::-1] / rate
        self.age = age                                 # s, of every hop kept
        self.w = np.exp(-age / 5.0)
        self.w_phase = np.exp(-age / 2.5)
        self.nfft = _pow2(n * 2.8)
        self.cand = np.exp(np.arange(math.log(67), math.log(186), 0.0025))
        k = np.array([1, 2, 3, 4, 6, 8, 12, 16])
        self.k_w = np.array([1.0, 1.0, 0.6, 1.3, 0.3, 1.0, 0.3, 0.6])
        lags = 60.0 / self.cand[:, None] * k * rate
        self.k_w = (lags < 0.72 * n) * self.k_w
        self.lag = np.minimum(lags.astype(np.int64), n - 2)
        self.lag_frac = lags - self.lag
        # Flat over the range DJs play in, falling off towards half-time.
        c = self.cand
        self.prior = np.clip(1 - 1.5 * np.clip(np.log2(92 / c), 0, 1) - 6 * np.clip(np.log2(c / 178), 0, 1), 0, 1)
        g = np.exp(-0.5 * (np.arange(-4, 5) / 1.6) ** 2)
        self.smooth = g / g.sum()
        self.reset()

    def reset(self):
        self.bpm, self.locked = 120.0, False
        self.confidence = 0.0
        self.hint, self.hint_until = None, 0.0         # from tapping
        self._forget()

    def _forget(self):
        self.age_locked = 0.0
        self.count, self.off_side = 0, 0
        self.rival, self.votes = 0.0, 0

    def push(self, flux, hits):
        self.flux.push(flux)
        self.hits.push(hits)

    def _comb(self):
        """Autocorrelation summed at multiples of each candidate beat length."""
        x = np.convolve(self.flux.last(self.n), self.smooth, "same")
        filled = self.w * (np.cumsum(x) > 0)
        total, self.heard = filled.sum(), np.count_nonzero(filled) / self.rate
        if total < 1 or x.max() < 0.05:
            return None
        x = (x - (x * filled).sum() / total) * filled
        ac = np.fft.irfft(np.abs(np.fft.rfft(x, self.nfft)) ** 2)[:self.n]
        aw = np.fft.irfft(np.abs(np.fft.rfft(filled, self.nfft)) ** 2)[:self.n]
        ok = aw > 0.04 * aw[0]
        ac = np.where(ok, ac / np.maximum(aw, 1e-9), 0) / (ac[0] / aw[0] + 1e-12)
        a, b = ac[self.lag], ac[self.lag + 1]
        w = self.k_w * ok[self.lag + 1]
        return ((a + (b - a) * self.lag_frac) * w).sum(1) / np.maximum(w.sum(1), 2.0)

    def estimate(self, now, seconds):
        """Update bpm. `seconds` = time since the previous estimate."""
        comb = self._comb()
        if comb is None:
            self.confidence = 0.0
            return
        score = comb * self.prior
        if self.hint and now < self.hint_until:
            score = score * np.exp(-0.5 * (np.log(self.cand / self.hint) / 0.04) ** 2)
        i = int(np.argmax(score))
        top, best = score[i], self._refine(comb, i)
        if not self.locked:
            self.confidence = float(top)
            self._vote(best)
            if self.votes >= 3 and (top > 0.5 or top > 0.22 and self.heard > 2.5):
                self.bpm, self.locked = best, True
                self._forget()
            return

        self.age_locked += seconds
        near = np.abs(np.log(self.cand / self.bpm)) < 0.03
        j = int(np.argmax(np.where(near, comb, -9)))
        here = float(comb[j])
        self.confidence = max(0.0, here)
        # Still the same tempo: average harder and harder, but notice a
        # pitch-fader move (error persistently on one side).
        if here > 0.15:
            err = self._refine(comb, j) / self.bpm - 1
            side = int(np.sign(err)) if abs(err) > 0.0015 else 0
            self.off_side = self.off_side + side if side * self.off_side >= 0 and side else side
            if abs(self.off_side) >= 5:
                self.count = min(self.count, 4)
            self.count += 1
            self.bpm *= 1 + err / min(self.count, 24)
        # A different tempo must win clearly, for a while; longer if it is just
        # another reading of the same rhythm (half, double, 3:2...).
        ratio = abs(math.log2(best / self.bpm))
        if ratio < 0.045 or top < 0.22 or top < 1.12 * score[j]:
            self.votes = max(0, self.votes - 1)
            return
        related = min(abs(ratio - r) for r in (1.0, 0.585, 0.415)) < 0.03
        self._vote(best)
        if self.votes * seconds >= (4.0 if related and self.age_locked > 8 else 1.0):
            self.bpm = best
            self._forget()

    def _vote(self, bpm):
        self.votes = self.votes + 1 if abs(bpm / (self.rival or 1) - 1) < 0.02 else 1
        self.rival = bpm

    def _refine(self, comb, i):
        if not 0 < i < len(comb) - 1:
            return float(self.cand[i])
        a, b, c = comb[i - 1:i + 2]
        d = a - 2 * b + c
        return float(self.cand[i] * math.exp(0.0025 * (0.5 * (a - c) / d if d < 0 else 0.0)))

    def phase(self, at):
        """Beat phase at the newest hop, by folding the hits at the current bpm.

        Returns (phase, support, rivalry): support ~1 when every recent beat
        carried a full hit; rivalry is how much better than `at` it fits.
        """
        B = 96
        f = self.bpm / 60.0
        ph = (-self.age * f) % 1.0
        x = self.hits.last(self.n) * self.w_phase
        h = np.bincount((ph * B).astype(np.int64) % B, x, B)
        k = np.exp(-0.5 * (np.arange(-6, 7) / (0.012 * f * B)) ** 2)
        h = np.convolve(np.concatenate([h[-6:], h, h[:6]]), k, "valid")
        i = int(np.argmax(h))
        a, b, c = h[i - 1], h[i], h[(i + 1) % B]
        d = a - 2 * b + c
        peak = (i + 0.5 + (0.5 * (a - c) / d if d < 0 else 0.0)) / B
        beats = 2.5 * f                                # weight of all beats in view
        here = h.take(int(-at % 1.0 * B) + np.arange(-1, 2), mode="wrap").max()
        return -peak % 1.0, float(b / beats), float(b / max(here, 1e-6))


class Bars:
    """Finds beat 1 of the bar from what tends to happen there."""

    def __init__(self):
        self.score = np.zeros(4)
        self.before = 0.0
        self.usual = 0.1                # typical change between beat pairs
        self.recent = [np.zeros(TONAL)] * 3
        self.idle = 0

    def beat(self, slot, kick, snare, bands):
        """Evidence of one finished beat. Returns beats to skip (usually 0)."""
        # Claps fall on two and four, kicks favour the one.
        evidence = 0.8 * kick - 0.8 * snare
        # Chords, bass lines and sections change on the one: compare two beats
        # with the two before, which cancels the rhythm. (Seen a beat late.)
        a, b, c = self.recent
        self.recent = [b, c, bands]
        change = float(np.abs(c + bands - a - b).sum() / ((a + b + c + bands).sum() + 0.2))
        self.score[slot - 1] += min(2.0, max(0.0, change - self.before) / self.usual)
        self.before = change
        self.usual += (max(0.02, change) - self.usual) * 0.06
        if kick > 0.3:                                 # kick back after a gap
            evidence += 2.5 if self.idle >= 7 else 0.0
            self.idle = 0
        else:
            self.idle += 1
        self.score *= 0.985
        self.score[slot] += evidence
        best = int(np.argmax(self.score))
        lead = self.score[best] - self.score[0]
        if slot != 3 or best == 0 or lead < 1.8 + 0.12 * (self.score[best] - self.score.mean()):
            return 0
        self.score = np.roll(self.score, -best)
        return (4 - best) % 4


class Analyzer:
    def __init__(self, samplerate=48000):
        self.samplerate = sr = int(samplerate)
        self.gain = 1.0                 # manual trim on top of the auto gain
        self.sensitivity = 1.0          # of the hit detectors
        self.hop = max(16, round(sr * HOP_S))
        self.rate = sr / self.hop

        # -- windows and band matrices
        self.n_long, self.n_short = _pow2(sr * 0.0427), _pow2(sr * 0.0107)
        self.n_deep = self.n_long * 4
        self.w_long = _asym_window(self.n_long, self.n_long // 8)
        self.w_short = _asym_window(self.n_short, self.n_short // 2)
        self.w_deep = _asym_window(self.n_deep, self.n_deep // 5)
        self.audio = _Ring(self.n_deep + sr)
        self.pending = 0                # samples pushed but not analysed yet
        self.received = 0

        def rows(bands, n):
            f = np.fft.rfftfreq(n, 1 / sr)
            m = np.zeros((len(f), len(bands)), np.float32)
            for i, (lo, hi) in enumerate(bands):
                m[:, i] = np.clip(np.minimum((f - lo) * n / sr, (hi - f) * n / sr) + 1, 0, 1)
            return m

        self.m_det = [rows([b[:2] for b in _DET if b[2] == w], n) for w, n in ((0, self.n_long), (1, self.n_short))]
        self.m_env = rows(_ENV, self.n_long)
        self._init_spectrum(sr)

        # -- levels: slowly forgetting peaks everything is measured against
        self.det_ref = np.zeros(len(_DET))
        self.env_ref = np.zeros(len(_ENV))
        self.trail = np.zeros((6, len(_DET)))
        self.clicks = np.zeros(4)
        self.env = np.zeros(len(_ENV))
        self.level = 0.0
        self.quiet_for, self.presence = 1e9, 0.0

        r = self.rate
        self.kick = _Hit(0.20, 0.50, 0.130, 0.078, r)
        self.snare = _Hit(0.09, 0.50, 0.090, 0.087, r)
        self.hat = _Hit(0.14, 0.50, 0.060, 0.040, r)

        # -- beat clock
        self.tempo = Tempo(r)
        self.bars = Bars()
        self.phi, self.shift = 0.0, 0   # beats elapsed; whole beats relabelled
        self.offset = None              # stream time - wall time
        self.wall, self.since_push = 0.0, 0.0
        self.target = None              # (phase, wall time) to steer towards
        self.disagree = 0.0
        self.phase_locked = False
        self.trust_until = 0.0          # the user tapped: do not contradict
        self.locked_bpm = None
        self.offset_ms = 0.0
        self.taps = []
        self.last_now = None
        self.t_est = 0.0
        self.beat_hits = [0.0, 0.0]
        self.beat_bands, self.beat_time = np.zeros(N_BANDS), 1e-6
        self.beat_closed = 0

        # -- structure
        self.low_now = None             # these three come from _analyse
        self.high_now = self.density = 0.0
        self.low_fast = self.low_slow = 0.0
        self.low_ref = 0.0
        self.bass_heard = self.bassless = 0.0
        self.hi_fast = self.hi_slow = self.roll_fast = self.roll_slow = 0.0
        self.energy = self.build = self.drop = 0.0
        self.since_drop = 1e9

    # ================================================================ input
    def push(self, samples):
        x = np.asarray(samples, np.float32).reshape(-1)
        if not len(x):
            return
        if not np.isfinite(x).all():
            x = np.nan_to_num(x, posinf=0, neginf=0)
        self.audio.push(x)
        self.received += len(x)
        self.pending = min(self.pending + len(x), self.audio.size - self.n_deep)
        self.since_push = 0.0

    # ================================================================ controls
    def lock_bpm(self, value=None):
        """Fix the tempo (phase still follows the music); None = automatic."""
        self.locked_bpm = float(np.clip(value, 40, 240)) if value else None

    def nudge(self, ms):
        """Shift the beat clock; positive makes the visuals earlier, to make up
        for projector latency. Accumulates in `offset_ms`."""
        self.offset_ms += ms

    def tap(self):
        """Call on every tap. From the 4th on it sets tempo and phase."""
        t = self.wall
        if self.taps and t - self.taps[-1] > 2.0:
            self.taps = []
        self.taps = (self.taps + [t])[-12:]
        if len(self.taps) < 4:
            return
        i = np.arange(len(self.taps))
        period, start = np.polyfit(i, self.taps, 1)
        bpm = 60.0 / max(period, 0.2)
        self.tempo.hint, self.tempo.hint_until = bpm, t + 90
        if not self.tempo.locked or abs(bpm / self.tempo.bpm - 1) > 0.03:
            self.tempo.bpm, self.tempo.locked = bpm, True
            self.tempo._forget()
        self.trust_until = t + 20
        self.target = (-(start + period * i[-1] - t) / period % 1.0, t)
        self.phase_locked = True

    def resync(self):
        """The bar (and the 16-bar phrase) starts on the beat nearest to now."""
        p = self.phi % 1.0
        if 0.25 < p < 0.75 or not self.phase_locked:   # the grid itself is off
            self.phi = math.floor(self.phi) + 1.0
            self.target = (0.0, self.wall)
            self.trust_until = self.wall + 20
        self._start_phrase()

    def _start_phrase(self):
        n = round(self.phi) + self.shift
        self.shift += -n % 64
        self.bars.score = np.array([4.0, 0, 0, 0])

    # ================================================================ output
    def frame(self, now, dt) -> AudioFrame:
        step = now - self.last_now if self.last_now is not None else dt
        if not 0 <= step < 5:                          # clock paused or replaced
            step = dt
        self.last_now = now
        self.wall += step
        self.since_push += step

        n_hops = self.pending // self.hop
        hits = self._analyse(n_hops) if n_hops else (False, False, False)
        if n_hops:
            self._follow_stream(step)
        elif self.since_push > 0.25:                   # device gone: let it fall
            self.quiet_for += step
        silent = self.quiet_for > 0.4
        self._decay(hits, step, silent)

        self.t_est += step
        if self.t_est >= 0.2 and not silent:
            self.tempo.estimate(self.wall, self.t_est)
            self._measure_phase(self.t_est)
            self.t_est = 0.0
        if self.quiet_for > 6.0 and self.tempo.locked:
            self.tempo.locked = self.phase_locked = False
            self.tempo._forget()
        spectrum = self._spectrum(step, silent)
        self.beat_bands += self.sp * step
        self.beat_time += step
        beat = self._advance(step, hits)
        self._structure(step, silent)

        bpm = self.locked_bpm or self.tempo.bpm
        p = self.phi % 1.0
        count = int(self.phi) + self.shift
        g = self.gain * self.presence
        e = np.minimum(1.0, self.env * g)
        return AudioFrame(
            time=now, dt=dt, level=min(1.0, self.level * g),
            bass=float(e[0]), lowmid=float(e[1]), mid=float(e[2]), high=float(e[3]),
            kick=self.kick.value, snare=self.snare.value, hat=self.hat.value, drop=self.drop,
            bpm=float(bpm), beat=beat, beat_phase=p, bar_phase=(count % 4 + p) / 4,
            phrase_phase=(count % 64 + p) / 64, beat_count=count,
            energy=min(1.0, self.energy), buildup=min(1.0, self.build), signal=not silent,
            spectrum=spectrum, waveform=self._waveform(),
        )

    # ================================================================ hops
    def _analyse(self, n):
        """Run the detectors over `n` new hops; returns (kick, snare, hat)."""
        hop, a = self.hop, self.audio
        skip = self.pending - n * hop                  # left for the next frame
        self.pending = skip

        def spectra(size, window):
            x = a.last(size + (n - 1) * hop, skip)
            x = np.lib.stride_tricks.sliding_window_view(x, size)[::hop]
            s = np.fft.rfft(x * window, axis=1)
            return s.real ** 2 + s.imag ** 2, x

        long, x = spectra(self.n_long, self.w_long)
        short, _ = spectra(self.n_short, self.w_short)
        rms = np.sqrt(np.mean(x[:, -self.n_short * 2:] ** 2, axis=1))
        det = np.sqrt(np.hstack([long @ self.m_det[0], short @ self.m_det[1]]))
        env = np.sqrt(long @ self.m_env)

        d = 1 / self.rate
        live = rms >= GATE
        if live.any():
            if self.quiet_for > 6:                     # new session: learn afresh
                self.det_ref[:] = self.env_ref[:] = 0
                self.low_ref = self.bass_heard = self.bassless = 0
            self.quiet_for = d * int(np.argmax(live[::-1]))
        else:
            self.quiet_for += n * d
        det *= live[:, None]
        env *= live[:, None]

        # Everything is relative to the loudest-lately of its band. A band far
        # below the others is not blown up to full scale: its reference has a
        # floor.
        for ref, x in ((self.det_ref, det), (self.env_ref, env)):
            top = x.max(0)
            speed = 1 - math.exp(-n * d / 0.03) if ref.any() else 1.0
            ref += np.where(top > ref, (top - ref) * speed, ref * (math.exp(-n * d / 15.0) - 1))
        v = np.minimum(det / (np.maximum(self.det_ref, self.det_ref.max() * _DET_FLOOR) + 1e-9), 1.5)
        e = np.minimum(env / (np.maximum(self.env_ref, self.env_ref.max() * _ENV_FLOOR) + 1e-9), 1.2) ** 0.8

        # Onsets: rise of each band over its minimum 2-3 hops earlier.
        past = np.vstack([self.trail, v])
        self.trail = past[-6:]
        up = np.maximum(0, v - np.minimum(past[4:-2], past[3:-3]))
        # Kick: a big rise of the low end (slower, as its window is longer)
        # with a click in the 20 ms before; a bass note has little of it.
        click = np.concatenate([self.clicks, np.minimum(1, 1.2 * up[:, MID:HAT].sum(1))])
        self.clicks = click[-4:]
        click = np.lib.stride_tricks.sliding_window_view(click, 5).max(1)
        low = np.maximum(0, v[:, LOW] - np.minimum(past[2:-4, LOW], past[:-6, LOW]))
        # Snares and claps are noise that *lasts*; a kick's click is gone 10 ms
        # later, and a hat has little below 4 kHz.
        last = np.minimum(np.minimum(v, past[5:-1]), past[4:-2])[:, MID:HAT]
        noise = np.maximum(0, last - np.minimum(past[1:-5], past[:-6])[:, MID:HAT])
        snare = (0.4 * noise.mean(1) + 0.6 * np.cbrt(noise.prod(1))) * (0.8 + 0.2 * np.minimum(1, 2 * up[:, BODY]))
        # A bass note under a snare looks like a kick, only weaker.
        kick = low * (0.45 + 0.55 * click) * (1 - 0.4 * np.minimum(1, 2 * snare))
        hat = up[:, HAT]
        fired = tuple(h.scan(score, self.sensitivity)
                      for h, score in ((self.kick, kick), (self.snare, snare), (self.hat, hat)))
        flux = kick + 0.7 * snare + 0.25 * hat + 0.15 * up[:, BODY]
        self.tempo.push(flux, self.kick.relative(kick) + 0.6 * self.snare.relative(snare))

        attack, release = 1 - math.exp(-d / 0.012), 1 - math.exp(-d / 0.16)
        for row in e:
            self.env += (row - self.env) * np.where(row > self.env, attack, release)
        for lv in (e @ (0.4, 0.2, 0.25, 0.15)).tolist():
            self.level += (lv - self.level) * (attack if lv > self.level else 0.7 * release)
        self.density = float(flux.mean())
        self.low_now = float(np.sqrt(np.mean(det[:, LOW] ** 2)))
        self.high_now = float(np.sqrt(np.mean(env[:, 3] ** 2)))
        return fired

    def _decay(self, fired, dt, silent):
        for h, hit in zip((self.kick, self.snare, self.hat), fired):
            if not hit:
                h.value *= math.exp(-dt / h.tau)
                if h.value < 1e-3:
                    h.value = 0.0
        if self.since_push > 0.25:
            self.env *= math.exp(-dt / 0.15)
            self.level *= math.exp(-dt / 0.15)
        aim = 0.0 if silent else 1.0
        self.presence += (aim - self.presence) * (1 - math.exp(-dt / (0.35 if silent else 0.05)))

    # ================================================================ beat clock
    def _follow_stream(self, dt):
        """Track stream time minus wall time through the delivery jitter."""
        off = (self.received - self.pending) / self.samplerate - self.wall
        if self.offset is None or abs(off - self.offset) > 0.25:
            self.offset = off
        else:
            self.offset += (off - self.offset) * (1 - math.exp(-dt / 1.0))

    def _measure_phase(self, dt):
        t = self.tempo
        if self.locked_bpm:
            t.bpm, t.locked = self.locked_bpm, True
        if not t.locked or self.offset is None:
            return
        # Wall time at which the newest hop sounded (window centre -> onset).
        at = (self.received - self.pending) / self.samplerate - self.offset - ONSET_DELAY
        f = t.bpm / 60.0
        mine = self.phi - self.offset_ms * 1e-3 * f - (self.wall - at) * f
        theta, support, better = t.phase(mine)
        if support < 0.2:                              # breakdown: coast
            return
        err = abs(_wrap(theta - mine))
        if err > 0.12 and self.phase_locked:
            # Not where we think the beat is. Off-beat basses and rolls do
            # that too, so it has to be clearly better, for a while, and
            # there has to be a kick to prove it.
            sure = t.age_locked > 8
            kicks = self.kick.since * HOP_S < 2.5
            if not kicks or self.wall < self.trust_until or better < (1.25 if sure else 1.1):
                self.disagree = 0.0
                return
            self.disagree += dt
            if self.disagree < (1.6 if sure else 0.5):
                return
        else:
            self.disagree = 0.0
        self.target = (theta, at)
        if not self.phase_locked:
            self.phi += _wrap(theta - mine) % 1.0      # first lock: jump forward
            self.phase_locked = True

    def _advance(self, dt, hits):
        """Move the clock on, up to 15 % faster or slower to reach the target."""
        f = (self.locked_bpm or self.tempo.bpm) / 60.0
        step = dt * f
        if self.target:
            theta, at = self.target
            want = theta + (self.wall - at + self.offset_ms * 1e-3) * f
            err = _wrap(want - (self.phi + step))
            step += float(np.clip(err * (1 - math.exp(-dt / 0.25)), -0.15 * step, 0.15 * step))
            if self.wall - at > 2.0:
                self.target = None                     # stale: coast
        before = math.floor(self.phi)
        self.phi += step
        self._close_beat(hits)
        return math.floor(self.phi) > before

    def _close_beat(self, hits):
        """Just before the next beat, hand this one's evidence to `bars`."""
        heard = self.phi - 0.03 * self.tempo.bpm / 60  # detection takes ~30 ms
        for i, h in enumerate((self.kick, self.snare)):
            if hits[i] and abs(_wrap(heard)) < 0.15:
                self.beat_hits[i] = 1.0
        n = math.floor(self.phi + 0.15)
        if n == self.beat_closed:
            return
        self.beat_closed = n
        if self.phase_locked and self.quiet_for < 1:
            slot = (n - 1 + self.shift) % 4
            self.shift += self.bars.beat(slot, *self.beat_hits, self.beat_bands[:TONAL] / self.beat_time)
        self.beat_hits = [0.0, 0.0]
        self.beat_bands, self.beat_time = np.zeros(N_BANDS), 1e-6

    # ================================================================ structure
    def _structure(self, dt, silent):
        def ease(v, aim, tau):
            return v + (aim - v) * (1 - math.exp(-dt / tau))

        self.since_drop += dt
        self.drop = math.exp(-max(0.0, self.since_drop - 0.15) / 1.6) if self.since_drop < 12 else 0.0
        if silent or self.low_now is None:
            self.energy = ease(self.energy, 0.0, 1.5)
            self.build = ease(self.build, 0.0, 0.5)
            return

        # Low end compared with what this track's low end is when it plays.
        self.low_fast = ease(self.low_fast, self.low_now, 0.06)
        self.low_slow = ease(self.low_slow, self.low_now, 0.5)
        self.low_ref = max(self.low_ref * math.exp(-dt / 60.0), ease(self.low_ref, self.low_slow, 1.5))
        bass = self.low_slow / (self.low_ref + 1e-9)
        if bass > 0.55:
            self.bass_heard = min(30.0, self.bass_heard + dt)
            self.bassless = max(0.0, self.bassless - 3 * dt)
        elif bass < 0.35:
            self.bassless += dt

        # Drop: after a real absence, the low end is back at once, on a kick.
        needed = 1.5 if self.build > 0.45 else 3.5
        if (self.kick.since * HOP_S < 0.15 and self.bassless > needed and self.bass_heard > 4 and self.since_drop > 8
                and self.low_fast > 0.45 * self.low_ref):
            self.since_drop, self.drop = 0.0, 1.0
            self.bassless = self.build = 0.0
            self._start_phrase()

        # Build-up: no low end while highs and hit density climb.
        hi = 20 * math.log10(self.high_now + 1e-9)
        self.hi_fast, self.hi_slow = ease(self.hi_fast or hi, hi, 0.8), ease(self.hi_slow or hi, hi, 5.0)
        self.roll_fast, self.roll_slow = ease(self.roll_fast, self.density, 0.8), ease(self.roll_slow, self.density, 6.0)
        rising = np.clip((self.hi_fast - self.hi_slow) / 6.0, 0, 1)
        denser = np.clip(self.roll_fast / (self.roll_slow + 0.01) - 1.0, 0, 1)
        gone = np.clip((0.5 - bass) / 0.25, 0, 1) * min(1.0, self.bass_heard / 4)
        aim = gone * min(1.0, 0.9 * rising + 0.7 * denser)
        self.build = ease(self.build, aim, 1.0 if aim > self.build else (2.5 if gone > 0.5 else 0.4))

        loud = 0.5 * min(1.0, bass) + 0.5 * min(1.0, self.level * 1.5)
        self.energy = ease(self.energy, loud, 2.5 if loud > self.energy else 3.0)

    # ================================================================ pictures
    def _init_spectrum(self, sr):
        edges = np.geomspace(F_LO, F_HI, N_BANDS + 1)
        lo, hi = edges[:-1], np.minimum(edges[1:], sr / 2)
        mid = np.sqrt(lo * hi)
        self.sp_edges = []
        for n in (self.n_deep, self.n_long):
            df = sr / n                                # at least 1.5 bins wide
            half = np.maximum((hi - lo) / 2, 0.75 * df)
            at = np.stack([mid - half, mid + half]) / df + 0.5
            self.sp_edges.append((at.astype(np.int64), at % 1.0, 1 / (at[1] - at[0])))
        x = np.log2(mid / 300.0) * 2
        self.sp_mix = np.clip(x + 0.5, 0, 1).astype(np.float32)   # deep below 300 Hz
        self.sp_tilt = 4.0 * np.log2(mid / 1000.0)     # dB per octave of music's slope
        self.sp = np.zeros(N_BANDS)
        self.sp_ref = None
        self.sp_long = None
        self.sp_attack = 0.012 + 0.012 * (1 - np.linspace(0, 1, N_BANDS))
        self.sp_release = 0.22 - 0.10 * np.linspace(0, 1, N_BANDS)
        self.wave_gain = 0.0

    def _spectrum(self, dt, silent):
        aim = 0.0
        if not silent and self.since_push < 0.25:
            power = []
            for n, w, (i, frac, scale) in zip((self.n_deep, self.n_long), (self.w_deep, self.w_long), self.sp_edges):
                s = np.fft.rfft(self.audio.last(n) * w)
                c = np.zeros(len(s) + 1)               # running total of power
                np.cumsum(s.real ** 2 + s.imag ** 2, out=c[1:])
                lo, hi = c[i] + (c[i + 1] - c[i]) * frac
                power.append((hi - lo) * scale)
            p = power[0] * (1 - self.sp_mix) + power[1] * self.sp_mix
            db = 10 * np.log10(np.maximum(p, 1e-14)) + self.sp_tilt
            # Overall auto gain, plus half of a slow per-band one so dull and
            # bright masters both use the whole width.
            top = float(np.partition(db, -6)[-6])
            if self.sp_ref is None or self.sp_ref < -200:
                self.sp_ref, self.sp_long = top, db.copy()
            self.sp_ref += (top - self.sp_ref) * (1 - math.exp(-dt / (0.25 if top > self.sp_ref else 14.0)))
            up = db > self.sp_long
            self.sp_long += (db - self.sp_long) * (1 - np.exp(-dt / np.where(up, 0.4, 14.0)))
            own = np.clip(self.sp_ref - self.sp_long, 0, 16) * 0.5
            aim = np.clip((db + own - self.sp_ref + 36) / 38, 0, 1) ** 1.4 * self.gain
            aim = np.minimum(aim, 1.0)
        tau = np.where(aim > self.sp, self.sp_attack, self.sp_release if not silent else 0.35)
        self.sp += (aim - self.sp) * (1 - np.exp(-dt / tau))
        self.sp[self.sp < 1e-4] = 0
        return self.sp.astype(np.float32)

    def _waveform(self):
        """~21 ms of signal, started at a rising zero crossing so it stands still."""
        k = max(1, round(self.samplerate / 24000))
        n = N_WAVE * k
        x = self.audio.last(2 * n)
        y = x[:n + 1]
        cross = np.flatnonzero((y[:-1] <= 0) & (y[1:] > 0))
        start = 0
        if len(cross):                                 # the steepest, not noise
            size = np.convolve(np.abs(x), np.ones(64), "same")[cross]
            start = int(cross[np.argmax(size)])
        w = x[start:start + n].reshape(N_WAVE, k).mean(1)
        peak = float(np.abs(w).max())
        self.wave_gain = max(peak, self.wave_gain * 0.995, 1e-6)
        if self.since_push > 0.25:
            w = w * 0
        return np.clip(w * (0.9 * self.presence * self.gain / self.wave_gain), -1, 1).astype(np.float32)
