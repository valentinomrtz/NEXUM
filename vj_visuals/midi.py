"""MIDI input: optional, hot-plugged, with learn and soft takeover.

The hub knows nothing about the program: it is given a `controls` mapping
{id: Control} and calls Control.midi(value 0..1, pressed) on it."""
import logging
import re
import threading
import time
from collections import deque

log = logging.getLogger("vj.midi")
try:
    import rtmidi
except Exception as exc:                       # missing wheel, missing ALSA...
    rtmidi = None
    log.warning("MIDI unavailable: %s", exc)

NOTE, CC, PITCH = "note", "cc", "bend"


def device_name(port):
    """Stable name: rtmidi appends port numbers that change between boots."""
    return re.sub(r"(\s+\d+:\d+|\s+\d+)$", "", port).strip() or port


def parse(msg):
    """bytes -> (key, value 0..1, is_button) or None."""
    if len(msg) < 2 or msg[0] >= 0xF0:
        return None
    kind, ch = msg[0] & 0xF0, msg[0] & 0x0F
    if kind == 0x90 and len(msg) > 2:
        return f"{NOTE}:{ch}:{msg[1]}", msg[2] / 127, True
    if kind == 0x80:
        return f"{NOTE}:{ch}:{msg[1]}", 0.0, True
    if kind == 0xB0 and len(msg) > 2:
        return f"{CC}:{ch}:{msg[1]}", msg[2] / 127, False
    if kind == 0xE0 and len(msg) > 2:
        return f"{PITCH}:{ch}:0", (msg[1] | msg[2] << 7) / 16383, False
    return None


def label(key):
    kind, ch, n = key.split(":")
    return {NOTE: f"Pad {n}", CC: f"CC {n}", PITCH: "Pitch"}[kind] + f" · C{int(ch) + 1}"


class _Takeover:
    """A knob only takes over once it reaches the on-screen value."""

    def __init__(self):
        self.last_in = self.last_set = None

    def accept(self, value, current):
        ok = (abs(value - current) < 0.035
              or (self.last_set is not None and abs(current - self.last_set) < 0.012)
              or (self.last_in is not None and (self.last_in - current) * (value - current) <= 0))
        self.last_in = value
        self.last_set = value if ok else None
        return ok


class MidiHub:
    SCAN = 2.0

    def __init__(self, controls, settings, on_change=lambda: None):
        self.controls, self.settings, self.on_change = controls, settings, on_change
        self.learning = None                   # control id waiting for a knob/pad
        self.ghost = {}                        # control id -> physical position not yet picked up
        self.last = None                       # (device, key, time) for the activity light
        self.devices, self.busy = {}, set()    # {port name: MidiIn}, ports held by another program
        self.error = None if rtmidi else "rtmidi"
        self._queue, self._takeover, self._cc_down = deque(maxlen=2048), {}, {}
        self._stop = threading.Event()
        self._thread = None

    # -- devices (background thread: enumeration can be slow on Windows) --------
    def start(self):
        if rtmidi:
            self._thread = threading.Thread(target=self._scan_loop, name="midi-scan", daemon=True)
            self._thread.start()

    def _scan_loop(self):
        probe = None
        while not self._stop.is_set():
            try:
                probe = probe or rtmidi.MidiIn()
                self._sync(probe.get_ports())
                self.error = None
            except Exception as exc:
                if self.error is None:
                    log.warning("MIDI scan failed: %s", exc)
                self.error = str(exc) or "?"
            self._stop.wait(self.SCAN if self.error is None else 10.0)

    def _sync(self, ports):
        ports = [p for p in ports if "through" not in p.lower() and "rtmidi" not in p.lower()]
        for gone in [p for p in self.devices if p not in ports]:
            self.devices.pop(gone).close_port()
            log.info("MIDI out: %s", gone)
        self.busy &= set(ports)
        for i, port in enumerate(ports):
            if port in self.devices:
                continue
            try:
                m = rtmidi.MidiIn()
                m.open_port(i)
                dev = device_name(port)
                m.set_callback(lambda ev, _=None, d=dev: self._queue.append((d, ev[0])))
                self.devices[port] = m
                self.busy.discard(port)
                log.info("MIDI in: %s", port)
            except Exception as exc:
                if port not in self.busy:
                    log.warning("MIDI port %s is busy: %s", port, exc)
                self.busy.add(port)

    @property
    def names(self):
        return [device_name(p) for p in list(self.devices)]

    def close(self):
        self._stop.set()
        for m in list(self.devices.values()):
            try:
                m.close_port()
            except Exception:
                pass
        self.devices = {}

    # -- mapping ----------------------------------------------------------------
    def bindings(self, control_id):
        return [(d, k) for d, m in self.settings["maps"].items() for k, c in m.items() if c == control_id]

    def bind(self, device, key, control_id):
        self.settings["maps"].setdefault(device, {})[key] = control_id
        self.on_change()

    def unbind(self, control_id):
        for m in self.settings["maps"].values():
            for k in [k for k, c in m.items() if c == control_id]:
                del m[k]
        self.ghost.pop(control_id, None)
        self.on_change()

    # -- per frame ----------------------------------------------------------------
    def poll(self):
        while self._queue:
            device, msg = self._queue.popleft()
            try:
                self.feed(device, msg)
            except Exception:
                log.exception("MIDI message %s", msg)

    def feed(self, device, msg):
        ev = parse(msg)
        if ev is None:
            return
        key, value, button = ev
        self.last = (device, key, time.monotonic())
        if self.learning:
            if button and value == 0:
                return
            target, self.learning = self.learning, None
            self.bind(device, key, target)
            self._takeover.pop((device, key), None)
            if button:
                return                         # do not fire while learning
        cid = self.settings["maps"].get(device, {}).get(key)
        c = self.controls.get(cid)
        if c is None:
            return
        if button:
            c.press(value) if value > 0 else c.release()
        elif c.continuous:
            t = self._takeover.setdefault((device, key), _Takeover())
            if not self.settings["takeover"] or t.accept(value, c.norm()):
                c.set_norm(value)
                self.ghost.pop(cid, None)
            else:
                self.ghost[cid] = value
        else:                                  # a knob/CC button on a switch
            was = self._cc_down.get((device, key), False)
            now = value > (0.4 if was else 0.6)
            self._cc_down[(device, key)] = now
            if now != was:
                c.press(1.0) if now else c.release()
