"""Real-time audio capture backed by the `soundcard` library.

Two modes:
  * loopback  -> records whatever is coming *out* of a speaker (system
                 audio), i.e. actually "connects to the sound card in use".
                 Works out of the box on Windows (WASAPI) and Linux
                 (PulseAudio/PipeWire monitor). On macOS, CoreAudio does not
                 allow this, so a virtual loopback device (e.g. BlackHole)
                 must be selected as a regular input instead.
  * microphone -> records a normal input device (mic, line-in, or a virtual
                 loopback device appearing as an input).

Capture runs on a background thread and pushes mono float32 blocks onto a
bounded queue that the render loop drains every frame.
"""
import queue
import sys
import threading

import numpy as np

_sc_module = None


def _sc():
    """Lazily imports `soundcard`.

    Deferred (rather than a top-level import) because soundcard's Linux
    backend connects to PulseAudio/PipeWire the moment it's imported, and
    also assumes `sys.argv[1]` exists (a quirk of its program-name
    inference) — neither should crash merely importing this module, only
    an actual attempt to use audio.
    """
    global _sc_module
    if _sc_module is None:
        argv_backup = sys.argv
        if len(sys.argv) < 2:
            sys.argv = sys.argv + ["vj-visuals"]
        try:
            import soundcard as sc
        except Exception as exc:
            raise RuntimeError(
                "Could not initialize the system audio backend (soundcard). "
                "On Linux this requires a running PulseAudio/PipeWire session. "
                f"Original error: {exc}"
            ) from exc
        finally:
            sys.argv = argv_backup
        _sc_module = sc
    return _sc_module


class AudioCapture:
    def __init__(self, samplerate=44100, blocksize=1024, max_queue=8):
        self.samplerate = samplerate
        self.blocksize = blocksize
        self._mic = None
        self._thread = None
        self._stop = threading.Event()
        self._error = None
        self.queue = queue.Queue(maxsize=max_queue)

    # -- device discovery -------------------------------------------------
    @staticmethod
    def list_speakers():
        return _sc().all_speakers()

    @staticmethod
    def list_microphones(include_loopback=True):
        return _sc().all_microphones(include_loopback=include_loopback)

    @staticmethod
    def default_speaker():
        return _sc().default_speaker()

    @staticmethod
    def default_microphone():
        return _sc().default_microphone()

    # -- opening a source ---------------------------------------------------
    def open_loopback(self, speaker=None):
        """Capture the audio being *played* through `speaker` (system default
        output if not given) — this is the "connect to the sound card in
        use" mode."""
        sc = _sc()
        speaker = speaker or sc.default_speaker()
        self._mic = sc.get_microphone(id=str(speaker.name), include_loopback=True)
        self._start()

    def open_microphone(self, mic=None):
        mic = mic or _sc().default_microphone()
        self._mic = mic
        self._start()

    def _start(self):
        self._stop.clear()
        self._error = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        try:
            with self._mic.recorder(samplerate=self.samplerate, blocksize=self.blocksize) as rec:
                while not self._stop.is_set():
                    data = rec.record(numframes=self.blocksize)
                    mono = data.mean(axis=1) if data.ndim > 1 else data
                    self._push(mono.astype(np.float32))
        except Exception as exc:  # surfaced to the main thread via read()
            self._error = exc

    def _push(self, block):
        try:
            self.queue.put_nowait(block)
        except queue.Full:
            try:
                self.queue.get_nowait()
            except queue.Empty:
                pass
            self.queue.put_nowait(block)

    def read(self, timeout=0.0):
        """Non-blocking-ish read of the next available block, or None."""
        if self._error is not None:
            err, self._error = self._error, None
            raise err
        try:
            return self.queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def close(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1.5)
        self._thread = None
        self._mic = None
