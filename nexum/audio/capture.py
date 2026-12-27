"""Listens to whatever the computer is playing, unattended.

What it hears
-------------
Windows gives every playback device a *loopback*: a copy of the shared mix it
is sending to the hardware (WASAPI, through the `soundcard` library). Linux has
the same thing as PulseAudio/PipeWire "monitors". macOS has none, so there a
virtual device such as BlackHole must be chosen as an input.

What it can NOT hear
--------------------
Loopback taps the Windows mixer, so audio that bypasses the mixer is invisible:
  * programs using an **ASIO** driver (common default in DJ software), and
  * programs using **WASAPI exclusive mode**.
The device then looks silent, or refuses to open because it is locked (which is
reported in `status`). The cure is on the DJ software's side: use the
shared-mode WASAPI / "Windows audio" output, or also send the master to the
computer's speakers. Otherwise feed the mixer's REC/BOOTH out into a line-in
and pick that input here. DRM-protected streams may also be muted by Windows.

How it works
------------
A supervisor thread owns the state; each open device is read by its own `_Tap`
thread, so a driver that blocks or crashes can never stall the program. In Auto
mode the supervisor stays on the device that carries signal. Only when that has
been silent for a while (or fails) are the other outputs opened briefly, and
the loudest one with music takes over.
"""
import logging
import queue
import sys
import threading
import time
import warnings
from collections import deque
from dataclasses import dataclass

import numpy as np

log = logging.getLogger("vj.audio")

SAMPLERATE = 48000
SILENCE = 1e-4            # RMS (-80 dBFS) below which a device counts as silent
SILENT_FOR = 2.5          # s of silence before Auto looks elsewhere
PROBE_TIME = 0.5          # s each device is listened to while searching
PROBE_TIMEOUT = 3.0       # s a device may take to deliver before it is skipped
REOPEN_EVERY = 1.5        # s between attempts on a device that failed
BUSY_RETRY = 2.0          # s between attempts on a device held in exclusive mode
_AUTO_WAIT = (0.5, 3.0)   # s between searches: first, and after backing off

BUSY = "locked by another program (ASIO or exclusive mode)"

# HRESULTs that deserve a human explanation
_ERRORS = {
    "0x8889000a": BUSY,
    "0x88890004": "disconnected",
    "0x88890008": "audio format not supported",
    "0x88890010": "Windows Audio service is not running",
    "0x80070005": "access denied (check Windows privacy settings)",
}


@dataclass(frozen=True)
class Source:
    id: str
    name: str
    kind: str             # "output" (loopback of a playback device) | "input"
    is_default: bool = False

    def __str__(self):
        return f"{self.name} ({self.kind})"


# -- soundcard / COM -----------------------------------------------------------
_sc_lock = threading.Lock()
_sc_module = None


def _load():
    argv = sys.argv
    if len(argv) < 2:                # soundcard reads sys.argv[1] for "-c"/"-m"
        sys.argv = [*(argv or ["vj"]), "vj"]
    try:
        import soundcard
    finally:
        sys.argv = argv
    # After the import: soundcard installs an "always" filter for it.
    warnings.filterwarnings("ignore", message="data discontinuity")
    return soundcard


def _sc():
    """Import soundcard late, in a thread of its own.

    Importing connects to PulseAudio on Linux. On Windows it initialises COM and
    *fails* if the thread already had it (it takes S_FALSE for an error), which
    is the case in every thread here; on the main thread it would clash with
    the GUI's COM setup.
    """
    global _sc_module
    with _sc_lock:
        if _sc_module is None:
            result = []

            def work():
                try:
                    result.append(_load())
                except BaseException as exc:
                    result.append(exc)

            t = threading.Thread(target=work, daemon=True, name="audio:import")
            t.start()
            t.join()
            if isinstance(result[0], BaseException):
                raise RuntimeError(f"cannot load the audio library: {result[0]!r}")
            _sc_module = result[0]
        return _sc_module


class _Com:
    """COM must be initialised in every thread that touches WASAPI."""

    def __enter__(self):
        self.done = False
        if sys.platform == "win32":
            import ctypes
            # S_OK or S_FALSE (already initialised) both need balancing
            self.done = ctypes.windll.ole32.CoInitializeEx(None, 0) in (0, 1)
        return self

    def __exit__(self, *exc):
        if self.done:
            import ctypes
            ctypes.windll.ole32.CoUninitialize()


def _explain(exc):
    text = str(exc) or type(exc).__name__
    for code, meaning in _ERRORS.items():
        if code in text.lower():
            return meaning
    return text


def _devices():
    """{id: (Source, soundcard microphone)} of everything recordable."""
    sc = _sc()
    defaults = set()
    for get in (sc.default_speaker, sc.default_microphone):
        try:
            dev = get().id
            # PulseAudio monitors have their own id; WASAPI loopbacks share it.
            defaults |= {dev, f"{dev}.monitor"} if get is sc.default_speaker else {dev}
        except Exception:
            pass                     # there may be no such device at all
    found = {}
    for mic in sc.all_microphones(include_loopback=True):
        try:
            kind = "output" if getattr(mic, "isloopback", False) else "input"
            name = mic.name.removeprefix("Monitor of ")
            found[mic.id] = (Source(mic.id, name, kind, mic.id in defaults), mic)
        except Exception as exc:     # vanished while we were asking
            log.debug("skipping a device: %s", exc)
    return found


class _Mono:
    """Fold a multichannel device to mono.

    DJ controllers often show up as one 4-channel device with the master on
    1/2 and the headphone cue on 3/4, and the cue must not drive the visuals.
    So channels 1/2 win whenever they have signal; otherwise the loudest pair
    is used (external-mixer setups with a deck per pair).
    """

    def __init__(self, samplerate):
        self.hold, self.quiet = samplerate, samplerate  # 1 s

    def __call__(self, data):
        if data.shape[1] <= 2:
            return data.mean(axis=1)
        pairs = [data[:, i:i + 2].mean(axis=1) for i in range(0, data.shape[1], 2)]
        rms = [float(np.sqrt(np.mean(p * p))) for p in pairs]
        self.quiet = 0 if rms[0] > SILENCE else self.quiet + len(data)
        return pairs[0] if self.quiet < self.hold else pairs[int(np.argmax(rms))]


class _Tap(threading.Thread):
    """Reads one device until told to stop. Never raises."""

    def __init__(self, source, mic, samplerate, blocksize):
        super().__init__(daemon=True, name=f"audio:{source.name}")
        self.source, self.mic = source, mic
        self.samplerate, self.blocksize = samplerate, blocksize
        self.sink = None                      # called with each mono block
        self.quit = threading.Event()
        self.opened = self.error = None
        self.rms = self.loudness = 0.0        # now / mean since opening
        self.last_signal = 0.0
        self.start()

    def stop(self):
        self.sink = None
        self.quit.set()

    @property
    def silent_for(self):
        return time.monotonic() - max(self.last_signal, self.opened or 0.0)

    def run(self):
        try:
            with _Com():
                self._record()
        except Exception as exc:
            self.error = _explain(exc)
            if not self.quit.is_set():            # a busy device is retried every 2 s: keep the log short
                (log.debug if self.error == BUSY else log.info)("%s: %s", self.source.name, exc)

    def _record(self):
        try:
            channels = max(1, int(self.mic.channels))
        except Exception:                     # soundcard asserts on odd formats
            channels = 2
        # WASAPI hands over ~10 ms packets whatever the buffer size, so there a
        # roomy buffer only adds safety; on PulseAudio it *is* the latency.
        block = self.samplerate // 5 if sys.platform == "win32" else self.blocksize
        mono, power, frames = _Mono(self.samplerate), 0.0, 0
        rec = self.mic.recorder(self.samplerate, channels=channels, blocksize=block)
        rec.__enter__()
        try:
            while not self.quit.is_set():
                # numframes=None: whatever is there, waiting for it if needed.
                # While a WASAPI device is silent this returns zeros every ~40 ms.
                data = rec.record(numframes=None)
                if not len(data):
                    time.sleep(0.002)
                    continue
                if not self.opened:           # counts from the first real data
                    self.opened = time.monotonic()
                x = np.nan_to_num(mono(data)).astype(np.float32)
                energy = float(x @ x)
                self.rms = (energy / len(x)) ** 0.5
                power, frames = power + energy, frames + len(x)
                self.loudness = (power / frames) ** 0.5
                if self.rms > SILENCE:
                    self.last_signal = time.monotonic()
                sink = self.sink
                if sink:
                    sink(x)
                # soundcard busy-polls WASAPI; rest for part of the packet.
                time.sleep(min(0.005, 0.4 * len(x) / self.samplerate))
        finally:
            try:
                rec.__exit__(None, None, None)
            except Exception:                 # normal when it was unplugged
                pass


class Meters:
    """Live level of every output, to show the user which one has the music.

    Lists the devices in the background; `items` is [(Source, rms or None)],
    with None for inputs (opening a microphone is left to an explicit choice)
    and for outputs that cannot be opened.
    """

    def __init__(self, samplerate=SAMPLERATE):
        self.samplerate, self.ready = samplerate, False
        self.error = ""
        self._sources, self._taps = [], {}
        self._quit = threading.Event()
        threading.Thread(target=self._run, daemon=True, name="audio:meters").start()

    @property
    def items(self):
        return [(s, self._level(s)) for s in self._sources]

    def _level(self, source):
        tap = self._taps.get(source.id)
        return None if tap is None or tap.error else tap.rms

    def problem(self, source):
        tap = self._taps.get(source.id)
        return tap.error if tap else None

    def close(self):
        self._quit.set()

    def _run(self):
        with _Com():
            try:
                while not self._quit.is_set():
                    try:
                        found, self.error = _devices(), ""
                    except Exception as exc:
                        found, self.error = {}, _explain(exc)
                        log.warning("cannot list audio devices: %s", exc)
                    for key in [k for k in self._taps if k not in found]:
                        self._taps.pop(key).stop()
                    for key, (src, mic) in found.items():
                        if src.kind == "output" and key not in self._taps:
                            self._taps[key] = _Tap(src, mic, self.samplerate, 1024)
                    self._sources = sorted((s for s, _ in found.values()),
                                           key=lambda s: (s.kind != "output", not s.is_default, s.name))
                    self.ready = True
                    self._quit.wait(3.0)
            finally:
                for tap in self._taps.values():
                    tap.stop()


class AudioInput:
    """`open()`, then `read()` every frame. Everything else looks after itself."""

    def __init__(self, samplerate=SAMPLERATE, blocksize=384):
        self.samplerate, self.blocksize = samplerate, blocksize
        self.status = "Closed"
        self.current = None                  # Source being heard, or None
        self.busy = None                     # Source held by another program, or None
        self._wanted = None                  # source id, None = Auto
        self._chunks, self._lock = deque(), threading.Lock()
        self._size, self._limit = 0, samplerate   # keep at most 1 s unread
        self._tap, self._checked = None, 0.0
        self._stuck = []                     # stopped taps that have not ended
        self._quit = threading.Event()
        self._thread = None

    # -- public --------------------------------------------------------------
    @staticmethod
    def sources(timeout=8.0):
        """Every device that can be listened to; default output first."""
        reply = queue.Queue()

        def work():
            try:
                with _Com():
                    reply.put([s for s, _ in _devices().values()])
            except Exception as exc:
                reply.put(exc)

        threading.Thread(target=work, daemon=True, name="audio:list").start()
        try:
            found = reply.get(timeout=timeout)
        except queue.Empty:
            found = RuntimeError("the audio system is not answering")
        if isinstance(found, Exception):
            log.warning("cannot list audio devices: %s", found)
            return []
        return sorted(found, key=lambda s: (s.kind != "output", not s.is_default, s.name))

    def open(self, source_id=None):
        """Listen to a Source.id, or to wherever the music is (None = Auto)."""
        self.close()
        self.busy = None
        self._wanted = getattr(source_id, "id", source_id)
        self._quit = threading.Event()
        self.status = "Searching for audio..."
        self._thread = threading.Thread(target=self._supervise, args=(self._quit,),
                                        daemon=True, name="audio:supervisor")
        self._thread.start()

    def read(self):
        """All mono samples captured since the last call (maybe none)."""
        with self._lock:
            chunks, self._chunks, self._size = self._chunks, deque(), 0
        return np.concatenate(chunks) if chunks else np.zeros(0, np.float32)

    @property
    def auto(self):
        return self._wanted is None

    @property
    def rms(self):
        tap = self._tap
        return tap.rms if tap and not tap.error else 0.0

    def close(self):
        self._quit.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=2.0)
        self._thread = None
        self.status = "Closed"
        self.busy = None
        self.read()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # -- supervisor thread -----------------------------------------------------
    def _write(self, x):
        with self._lock:
            self._chunks.append(x)
            self._size += len(x)
            while self._size > self._limit and len(self._chunks) > 1:
                self._size -= len(self._chunks.popleft())

    def _use(self, tap):
        """Make `tap` (or nothing) the one that feeds read()."""
        old, self._tap = self._tap, tap
        if old and old is not tap:
            self._drop(old)
        if tap:
            tap.sink = self._write
        self.current = tap.source if tap else None

    def _drop(self, tap):
        tap.stop()
        self._stuck.append(tap)

    def _open_tap(self, source, mic):
        """A new tap, unless an earlier one is still stuck in the driver."""
        for t in self._stuck:
            if t.source.id == source.id:
                t.join(timeout=0.5)            # a stopped tap ends within ms; a driver may hang it longer
        self._stuck = [t for t in self._stuck if t.is_alive()]
        if any(t.source.id == source.id for t in self._stuck):
            return None
        return _Tap(source, mic, self.samplerate, self.blocksize)

    def _alive(self, tap):
        """Is this tap still reading the device it was opened on?"""
        if tap is None or tap.error:
            return False
        # WASAPI reports an unplugged device as an error. PulseAudio silently
        # moves the stream to some other device, so there we have to look.
        now = time.monotonic()
        if sys.platform == "linux" and now - self._checked > 2.0:
            self._checked = now
            if tap.source.id not in _devices():
                tap.error = "disconnected"
        return not tap.error

    def _supervise(self, quit_):
        with _Com():
            step = self._auto() if self._wanted is None else self._manual()
            while not quit_.is_set():
                try:
                    delay = next(step)
                except Exception as exc:
                    # e.g. no audio service yet: keep trying for ever
                    status = f"Audio error: {_explain(exc)}"
                    if status != self.status:
                        log.warning("audio: %s", exc)
                    self.status = status
                    self._use(None)
                    delay = REOPEN_EVERY
                    step = self._auto() if self._wanted is None else self._manual()
                quit_.wait(delay)
            self._use(None)

    def _manual(self):
        name = "device"
        while True:
            entry = _devices().get(self._wanted)
            if entry is None:
                self.status = f"Waiting for {name} to be connected..."
                yield REOPEN_EVERY
                continue
            name = entry[0].name
            tap = self._open_tap(*entry)
            end = time.monotonic() + PROBE_TIMEOUT
            while tap and not tap.error and not tap.opened and time.monotonic() < end:
                yield 0.05                    # see whether it opens before trusting it
            if tap and tap.error == BUSY:
                self.busy = entry[0]
                log.info("%s is held in exclusive mode, waiting for it", name)
                tap = yield from self._while_busy()
                self.busy = None
                if tap is None:
                    continue
            self._use(tap)
            while self._alive(tap):
                if tap.opened:
                    quiet = " - silent" if tap.silent_for > SILENT_FOR else ""
                    self.status = f"Listening: {tap.source}{quiet}"
                yield 0.1
            self.status = f"{name}: {tap.error if tap else 'not responding'}, retrying..."
            self._use(None)
            yield REOPEN_EVERY

    def _probe(self, entries):
        """Open each entry briefly; returns the taps once they had time to be heard."""
        probes = [p for e in entries if (p := self._open_tap(*e))]
        deadline = time.monotonic() + PROBE_TIMEOUT
        while time.monotonic() < deadline and any(
                not p.error and (not p.opened or time.monotonic() - p.opened < PROBE_TIME) for p in probes):
            yield 0.05
        return probes

    def _while_busy(self):
        """The chosen device is held by another program. Keep listening to the
        best other output with music, try the chosen one every BUSY_RETRY s,
        and return its new tap as soon as it is free (None if it is gone)."""
        name, retry, search = self.busy.name, time.monotonic() + BUSY_RETRY, 0.0
        try:
            while True:
                now = time.monotonic()
                if now >= retry:
                    entry = _devices().get(self._wanted)
                    if entry is None:
                        return None           # unplugged: the caller waits for it
                    probes = yield from self._probe([entry])
                    if probes and not probes[0].error:
                        log.info("%s is free again", name)
                        return probes[0]
                    for p in probes:
                        self._drop(p)
                    retry = time.monotonic() + BUSY_RETRY
                tap = self._tap
                if not (self._alive(tap) and tap.silent_for < SILENT_FOR) and now >= search:
                    entries = [e for i, e in _devices().items() if e[0].kind == "output" and i != self._wanted
                               and not (tap and i == tap.source.id)]
                    probes = yield from self._probe(entries)
                    heard = [p for p in probes if not p.error and p.loudness > SILENCE]
                    if heard:
                        self._use(max(heard, key=lambda p: p.loudness))
                    elif tap and not self._alive(tap):
                        self._use(None)
                    for p in probes:
                        if p is not self._tap:
                            self._drop(p)
                    search = time.monotonic() + _AUTO_WAIT[1]
                tap = self._tap
                using = f", using {tap.source}" if self._alive(tap) and tap.silent_for < SILENT_FOR else ""
                self.status = f"{name} is {BUSY}{using}, retrying..."
                yield 0.1
        finally:
            self._use(None)

    def _auto(self):
        wait = _AUTO_WAIT[0]
        while True:
            tap = self._tap
            if self._alive(tap) and tap.last_signal and tap.silent_for < SILENT_FOR:
                self.status = f"Listening: {tap.source}"
                self.busy = None
                wait = _AUTO_WAIT[0]
                yield 0.1
                continue

            # Silent or gone: look at the other outputs, still reading this one.
            devices = _devices()
            if tap and (tap.error or tap.source.id not in devices):
                self._use(None)
                self.status = "Searching for audio..."
                tap = None
            entries = [e for e in devices.values() if e[0].kind == "output"]
            if not entries:                   # macOS: only inputs exist
                entries = [e for e in devices.values() if e[0].is_default]
            probes = [p for e in entries if not (tap and e[0].id == tap.source.id)
                      if (p := self._open_tap(*e))]
            try:
                deadline = time.monotonic() + PROBE_TIMEOUT
                while time.monotonic() < deadline and any(
                        not p.error and (not p.opened or time.monotonic() - p.opened < PROBE_TIME)
                        for p in probes):
                    yield 0.05
                if tap and tap.last_signal and tap.silent_for < SILENT_FOR:
                    continue                  # the music came back here
                heard = [p for p in probes if not p.error and p.loudness > SILENCE]
                if heard:
                    self._use(max(heard, key=lambda p: p.loudness))
                    log.info("audio found on %s", self._tap.source)
                    continue
                self.busy = next((p.source for p in probes if p.error == BUSY), None)
                if tap is None:               # wait on the most likely device
                    idle = [p for p in probes if not p.error]
                    if idle:
                        self._use(max(idle, key=lambda p: (bool(p.opened), p.source.is_default)))
                self.status = self._nothing(entries, probes)
            finally:
                for p in probes:
                    if p is not self._tap:
                        self._drop(p)
            # Waiting on self._tap meanwhile, so music there is heard at once.
            until = time.monotonic() + wait
            while time.monotonic() < until and not (self._tap and self._tap.last_signal
                                                    and self._tap.silent_for < SILENT_FOR):
                yield 0.05
            wait = min(_AUTO_WAIT[1], wait * 1.5)

    @staticmethod
    def _nothing(entries, probes):
        if not entries:
            return "No audio device found, waiting for one..."
        locked = [f"{p.source.name} is {p.error}" for p in probes if p.error and "locked" in p.error]
        return "Searching for audio..." + (f" ({locked[0]})" if locked else "")

