"""The program: windows, main loop and the glue between audio, autopilot,
engine, MIDI and UI. Rule number one: the show never stops."""
import argparse
import logging
import logging.handlers
import math
import os
import random
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

from . import __version__, genres
from .project import LOOK, Project, config_dir

log = logging.getLogger("vj.app")
DEMO = "demo"
TITLE = "NEXUM"
LOG_NAME = "nexum.log"


# -- platform -----------------------------------------------------------------------
def setup_logging():
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    try:
        h = logging.handlers.RotatingFileHandler(config_dir() / LOG_NAME, maxBytes=1 << 20, backupCount=2,
                                                 encoding="utf-8")
        h.setFormatter(fmt)
        root.addHandler(h)
    except OSError:
        pass
    if sys.stderr is not None and not getattr(sys, "frozen", False):
        h = logging.StreamHandler()
        h.setFormatter(fmt)
        h.setLevel(logging.WARNING)
        root.addHandler(h)
    sys.excepthook = lambda *e: log.critical("unhandled", exc_info=e)
    threading.excepthook = lambda a: log.error("thread %s", a.thread, exc_info=(a.exc_type, a.exc_value, a.exc_traceback))


def native_error(text):
    log.error("%s", text)
    try:
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x10)
        elif sys.platform == "darwin":
            body = text.replace("\\", "").replace('"', "'")
            subprocess.run(["osascript", "-e", f'display alert "{TITLE}" message "{body}" as critical'], timeout=300)
    except Exception:
        pass
    if sys.stderr:
        print(text, file=sys.stderr)


def prefer_fast_gpu():
    """Laptops with two GPUs give OpenGL programs the slow one unless Windows'
    own per-program graphics setting says otherwise. Same as choosing 'High
    performance' in Settings > Display > Graphics; used from the next start."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    import winreg
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\DirectX\UserGpuPreferences") as key:
            try:
                winreg.QueryValueEx(key, sys.executable)      # respect the user's choice
            except FileNotFoundError:
                winreg.SetValueEx(key, sys.executable, 0, winreg.REG_SZ, "GpuPreference=2;")
    except OSError as exc:
        log.info("gpu preference: %s", exc)


class KeepAwake:
    """Low CPU priority (the DJ software goes first) and no screen saver."""

    def __enter__(self):
        self.proc = None
        try:
            if sys.platform == "win32":
                import ctypes
                k = ctypes.windll.kernel32
                k.GetCurrentProcess.restype = ctypes.c_void_p
                k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x4000)       # BELOW_NORMAL
                k.SetThreadExecutionState(0x80000000 | 0x1 | 0x2)                        # CONTINUOUS|SYSTEM|DISPLAY
            else:
                os.nice(5)
                cmd = (["caffeinate", "-dims", "-w", str(os.getpid())] if sys.platform == "darwin" else
                       ["systemd-inhibit", "--what=idle:sleep", "--who=NEXUM", "--why=Live show",
                        "tail", f"--pid={os.getpid()}", "-f", "/dev/null"])
                self.proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                             stderr=subprocess.DEVNULL)
        except Exception as exc:
            log.info("keep-awake not available: %s", exc)
        return self

    def __exit__(self, *_exc):
        if self.proc:
            self.proc.terminate()
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)


# -- audio ----------------------------------------------------------------------------
class AudioHub:
    """AudioInput + Analyzer, or the demo track, behind one frame() call."""

    def __init__(self, settings):
        from .audio.demo import DemoTrack
        from .audio.frame import AudioFrame
        from .audio.tone import Tone
        self.settings = settings
        self.tone = Tone(**settings["tone"])
        self.demo, self.demo_t = DemoTrack(), 0.0
        self.input = self.analyzer = None
        self.last = AudioFrame()
        self.silent_for, self.heard = 0.0, False      # heard: there was music at some point
        self._switching = threading.Lock()
        self.source = settings["source"]
        try:
            from .audio.analyzer import Analyzer
            from .audio.capture import AudioInput
            self.input = AudioInput()
            self.analyzer = Analyzer(self.input.samplerate)
            self.apply()
        except Exception:
            log.exception("audio input unavailable, using the demo track")
            self.source = DEMO

    @property
    def is_demo(self):
        return self.source == DEMO

    def apply(self):
        if self.analyzer:
            self.analyzer.offset_ms = self.settings["offset_ms"]

    def set_tone(self, key, v):
        self.settings["tone"][key] = v = min(3.0, max(0.0, round(float(v), 3)))
        setattr(self.tone, key, v)

    def open(self, source):
        """None = Auto, DEMO, or a device id."""
        self.source = source if self.input or source == DEMO else DEMO
        self.silent_for = 0.0
        if self.input:                       # leaving the old device can take a while
            threading.Thread(target=self._switch, args=(self.source,), daemon=True, name="audio-switch").start()

    def _switch(self, source):
        with self._switching:
            if source != self.source:        # another choice was made meanwhile
                return
            if source == DEMO:
                self.input.close()
            else:
                self.input.open(source)

    def frame(self, now, dt):
        if self.is_demo or not self.analyzer:
            self.demo_t += dt
            self.last = self.demo.frame(self.demo_t, dt)
        else:
            x = self.input.read()
            if len(x):
                self.analyzer.push(x)
            self.last = self.analyzer.frame(now, dt)
            self.last.dt = dt
            self.heard = self.heard or self.last.signal
        self.silent_for = 0.0 if self.last.signal else self.silent_for + dt
        self.last = self.tone.apply(self.last)
        return self.last

    def recover(self, dt):
        """The analyser raised: carry on in silence with a new one."""
        from .audio.analyzer import Analyzer
        from .audio.frame import AudioFrame
        self.analyzer = Analyzer(self.input.samplerate)
        self.apply()
        self.last = AudioFrame(time=self.last.time + dt, dt=dt, bpm=self.last.bpm, energy=self.last.energy)
        return self.last

    def _call(self, name, *args):
        if self.is_demo or not self.analyzer:
            return
        getattr(self.analyzer, name)(*args)

    def tap(self):
        self._call("tap")

    def resync(self):
        self._call("resync")

    def nudge(self, ms):
        self._call("nudge", ms)
        self.settings["offset_ms"] = float(getattr(self.analyzer, "offset_ms", 0.0))

    def lock_bpm(self, bpm):
        self._call("lock_bpm", bpm)

    @property
    def name(self):
        cur = self.input.current if self.input else None
        return cur.name if cur else ""

    @property
    def rms(self):
        """Raw level of the device, before any analysis."""
        return self.input.rms if self.input and not self.is_demo else 0.0

    @property
    def busy(self):
        """Source held by another program in exclusive mode, or None."""
        return self.input.busy if self.input and not self.is_demo else None

    @property
    def exclusive(self):
        """Another program (DJ software in ASIO/exclusive mode) holds the device."""
        return bool(self.input) and "locked" in (self.input.status or "")

    def close(self):
        if self.input:
            self.input.close()


# -- the program ------------------------------------------------------------------------
class App:
    def __init__(self, args, project=None):
        import glfw
        self.glfw, self.args = glfw, args
        self.project = project or Project()
        p = self.project
        if args.lang:
            p["lang"] = args.lang
        self.toasts, self._failures = [], {}
        self.running, self.ready = True, False
        self.fps, self.gpu_ms, self.ui_ms = 60.0, 0.0, 0.0
        self._period = 1 / 60
        self._make_window()
        self._make_engine()

        from .autopilot import Autopilot, SceneInfo
        from .core.fx import FX
        from .midi import MidiHub
        from .output import Governor, OutputWindow
        from .ui import controls
        self.fx_defs = FX
        self.scene_order = list(self.engine.classes)
        ap = p["autopilot"]
        self.pilot = Autopilot({n: SceneInfo.of(c) for n, c in self.engine.classes.items()})
        self.pilot.enabled, self.pilot.exclude = ap["enabled"], set(ap["exclude"])
        self.sync_pilot()
        self.genres = self._prune_genres()
        self.genre = self.genres.get(p["genre"]) or self.genres["mix"]
        self.pilot.genre = self.genre
        self.audio = AudioHub(p["audio"])
        self.audio.open(DEMO if args.demo else p["audio"]["source"])

        self.base = {n: self._saved_params(n) for n in self.engine.classes}
        self.preset, self.look_index = None, None
        self.fx_user, self.fx_live = {}, {}
        self._look = dict(p["look"])
        self.blackout, self.freeze, self._dark = False, False, 0.0
        self._flash, self._last_flash = 0.0, -10.0
        self.output = OutputWindow(self.window, p["output"], self._on_key, self.toast)
        self.governor = Governor(p["output"]["fps"])
        self.apply_output_settings()
        self.engine.set_palette(p["palette"] if p["palette"] in self.palettes else self.palettes[0], instant=True)
        self.controls = controls.build(self)
        self.midi = MidiHub(self.controls, p["midi"], p.touch)
        from .ui import ControlUI
        self.ui = ControlUI(self)
        self._to_load = list(self.scene_order)
        self._queries, self._ticking, self._broken = [], False, 0
        self._t = time.perf_counter()
        self._deadline = self._t
        self._ui_skip = False

    # -- set-up ----------------------------------------------------------------------
    def _make_window(self):
        glfw, w = self.glfw, self.project["window"]
        prefer_fast_gpu()
        from . import brand
        brand.claim_taskbar()
        if not glfw.init():
            raise RuntimeError("GLFW")
        glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 4)
        glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 1)
        glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
        glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, True)
        glfw.window_hint(glfw.VISIBLE, False)
        glfw.window_hint(glfw.MAXIMIZED, bool(w["maximized"] and not self.args.windowed))
        size = self.args.size or (w["w"], w["h"])
        self.window = glfw.create_window(max(960, size[0]), max(600, size[1]), TITLE, None, None)
        if not self.window:
            raise RuntimeError("OpenGL 4.1")
        brand.set_icon(glfw, self.window)
        glfw.set_window_size_limits(self.window, 960, 600, glfw.DONT_CARE, glfw.DONT_CARE)
        if w["x"] is not None and w["y"] is not None and not self.args.size:
            from .output import monitors
            if any(mx - 50 <= w["x"] < mx + mw - 100 and my - 50 <= w["y"] < my + mh - 100
                   for _n, _h, (mx, my, mw, mh), _r in monitors()):
                glfw.set_window_pos(self.window, w["x"], w["y"])
        glfw.show_window(self.window)
        glfw.make_context_current(self.window)
        glfw.swap_interval(0)
        glfw.set_key_callback(self.window, self._on_key)
        glfw.set_char_callback(self.window, lambda _w, c: self.ui.backend.on_char(c))
        glfw.set_cursor_pos_callback(self.window, lambda _w, x, y: self.ui.backend.on_mouse_pos(x, y))
        glfw.set_cursor_enter_callback(self.window, lambda _w, e: None if e else self.ui.backend.on_mouse_leave())
        glfw.set_mouse_button_callback(self.window, lambda _w, b, a, _m: self.ui.backend.on_mouse_button(b, a))
        glfw.set_scroll_callback(self.window, lambda _w, x, y: self.ui.backend.on_scroll(x, y))
        # Windows blocks poll_events() while a window is dragged: keep the show going from inside.
        glfw.set_window_refresh_callback(self.window, lambda _w: self._reenter())
        glfw.set_window_pos_callback(self.window, lambda *_a: self._reenter())

    def _reenter(self):
        if getattr(self, "ready", False) and not self._ticking:
            self.tick()

    def _make_engine(self):
        import moderngl
        self.ctx = moderngl.create_context(require=410)
        info = self.ctx.info
        self.gpu_name = f"{info.get('GL_RENDERER', '?')}"
        log.info("%s %s | %s | %s", TITLE, __version__, self.gpu_name, info.get("GL_VERSION"))
        from .core.engine import Engine
        from .core.palette import PALETTES
        self.palettes = list(PALETTES)
        self.engine = Engine(self.ctx, self._resolution())

    def _resolution(self):
        from .output import RESOLUTIONS
        if self.args.res:
            return self.args.res
        res = self.project["output"]["res"]
        if res == "output" and getattr(self, "output", None):
            m = self.output.monitor or self.output.projector()
            if m:
                return m[2][2:]
        return RESOLUTIONS.get(res, RESOLUTIONS["1080"])

    def _prune_genres(self):
        e = self.engine
        return {k: genres.prune(g, e.classes, {d.key for d in self.fx_defs}, e.transitions.NAMES, self.palettes)
                for k, g in genres.GENRES.items()}

    def _saved_params(self, name):
        cls, saved = self.engine.classes[name], self.project["params"].get(name, {})
        return {q.key: min(q.hi, max(q.lo, saved.get(q.key, q.default))) for q in cls.params}

    # -- settings the UI changes --------------------------------------------------------
    def sync_pilot(self):
        ap = self.project["autopilot"]
        for k in ("bars", "palettes", "presets", "flash", "modulate"):
            setattr(self.pilot, k, ap[k])
        self.pilot.fx_amount = ap["fx"]

    def set_pilot_option(self, key, value):
        self.project["autopilot"][key] = value
        self.project.touch()
        self.sync_pilot()

    def apply_output_settings(self):
        o = self.project["output"]
        self.governor.enabled, self.governor.ceiling = o["auto_quality"], o["quality"]
        self.engine.resize(self._resolution())
        self.project.touch()

    def set_projector(self, on):
        self.project["projector"]["enabled"] = bool(on)
        self.project.touch()

    def set_pattern(self, on):
        self.output.pattern = bool(on)
        if on and not self.output.is_open:
            self.toggle_output()

    def toggle_output(self):
        if self.output.is_open:
            self.output.close()
            return
        ok = self.output.open(fullscreen=not self.args.windowed)
        self._after_output_open(ok)

    _windowed = None                                   # (x, y, w, h, maximized) while the control window is full screen

    @property
    def window_fullscreen(self):
        return self._windowed is not None

    def toggle_window_fullscreen(self):
        """Control window full screen, borderless on its own monitor: no video-mode
        change, so a projector on another monitor is never disturbed."""
        g = self.glfw
        if self._windowed:
            x, y, w, h, maxed = self._windowed
            self._windowed = None
            g.set_window_attrib(self.window, g.DECORATED, True)
            g.set_window_size_limits(self.window, 960, 600, g.DONT_CARE, g.DONT_CARE)
            g.set_window_pos(self.window, x, y)
            g.set_window_size(self.window, w, h)
            if maxed:
                g.maximize_window(self.window)
            return
        m = self.output.home()
        if m is None:
            return
        maxed = bool(g.get_window_attrib(self.window, g.MAXIMIZED))
        if maxed:
            g.restore_window(self.window)
        self._windowed = (*g.get_window_pos(self.window), *g.get_window_size(self.window), maxed)
        mx, my, mw, mh = m[2]
        g.set_window_attrib(self.window, g.DECORATED, False)
        g.set_window_pos(self.window, mx, my)
        g.set_window_size(self.window, mw, mh)

    def _after_output_open(self, ok):
        if not ok:
            self.toast("output_failed", warn=True)
        elif self.project["projector"]["enabled"] is None and len(self.output.monitors) > 1:
            self.set_projector(True)
            self.toast("projector_auto")
        if self.project["output"]["res"] == "output":
            self.engine.resize(self._resolution())

    def set_audio_source(self, source):
        if source != DEMO:                             # never start the next show on the fake track
            self.project["audio"]["source"] = source
            self.project.touch()
        self.audio.open(source)

    def set_tone(self, key, v):
        """Sensitivity: 1 = normal, 0 = ignore, 3 = maximum."""
        self.audio.set_tone(key, v)
        self.project.touch()

    def reset_tone(self):
        for key in self.project["audio"]["tone"]:
            self.set_tone(key, 1.0)

    def toast(self, key, warn=False, **fmt):
        self.toasts = [t for t in self.toasts if t["key"] != key][-3:]
        self.toasts.append(dict(key=key, warn=warn, fmt=fmt, t=time.monotonic()))

    # -- performance actions ---------------------------------------------------------------
    def set_autopilot(self, on):
        self.pilot.enabled = bool(on)
        self.pilot.hold = False
        self.set_pilot_option("enabled", bool(on))

    def set_hold(self, on):
        self.pilot.hold = bool(on)

    def set_blackout(self, on):
        self.blackout = bool(on)
        if self.freeze:
            self.freeze = False

    def set_freeze(self, on):
        self.freeze = bool(on)

    def set_master(self, v):
        self.project["master"] = float(v)

    def set_look(self, key, v):
        self.project["look"][key] = float(v)
        self.project.touch()

    def reset_look(self):
        self.project["look"] = {**LOOK, **self.genre.look}

    def set_fx(self, key, v):
        v = min(1.0, max(0.0, float(v)))
        self.fx_user[key] = v
        if v > 0.05:
            self.project["fx"][key] = v
            self.project.touch()

    def fx_amount(self, key):
        return self.project["fx"].get(key, 0.6)

    def set_exclude(self, name, excluded):
        (self.pilot.exclude.add if excluded else self.pilot.exclude.discard)(name)
        self.project["autopilot"]["exclude"] = sorted(self.pilot.exclude)
        self.project.touch()
        if self.pilot.next in self.pilot.exclude:
            self.pilot.prepare(self.audio.last.energy)

    def set_genre(self, key):
        self.genre = self.pilot.genre = self.genres[key]
        self.project["genre"] = key
        self.reset_look()
        self.preset = None
        pool = self.pilot.pool()
        self.pilot.prepare(self.audio.last.energy)
        cur = self.engine.current
        if cur is None or cur.name not in pool:
            cue = self.pilot.cue("smooth", self.audio.last.energy, "genre")
            if cue:
                cue.beats = min(cue.beats, 8)
                self.play(cue)
        elif self.genre.palettes and self.engine.palette_name not in self.genre.palettes:
            self.set_palette(self.genre.palettes[0])

    def set_palette(self, name):
        self.engine.set_palette(name)
        self.project["palette"] = name
        self.pilot._palette_age = 0.0

    def step_palette(self, d):
        i = self.palettes.index(self.engine.palette_name) if self.engine.palette_name in self.palettes else 0
        self.set_palette(self.palettes[(i + d) % len(self.palettes)])

    def step_transition(self):
        names = ["", *self.engine.transitions.NAMES]
        t = self.project["transition"]
        t["name"] = names[(names.index(t["name"]) + 1) % len(names)] if t["name"] in names else ""
        self.project.touch()

    def launch(self, name, preset=None, palette=None):
        """The user picked a scene."""
        from .autopilot import Cue
        cur = self.engine.current
        if cur is not None and cur.name == name and preset is None:
            return
        if palette is None and self.genre.palettes:
            liked = self.engine.classes[name].palettes
            if self.engine.palette_name not in liked and self.engine.palette_name not in self.genre.palettes:
                palette = self.genre.palettes[0]
        self.play(Cue(name, random.choice(self.genre.smooth), min(4, self.genre.blend), palette, preset, reason="user"))

    def play(self, cue):
        if cue.scene is None:
            if cue.palette:
                self.set_palette(cue.palette)
            return
        s = self.engine.load(cue.scene)
        if s is None:
            self._drop_broken()
            return
        t, name, beats = self.project["transition"], cue.transition, cue.beats
        if cue.reason != "drop":
            name = t["name"] if t["name"] in self.engine.transitions.NAMES else name
            beats = {0: beats, -1: 0}.get(t["beats"], t["beats"])
        self.preset, self.look_index = cue.preset, None
        self.base[cue.scene] = self._saved_params(cue.scene)
        if cue.preset:
            self.base[cue.scene].update(cue.preset.params)
        if cue.palette in self.palettes:
            self.set_palette(cue.palette)
        bpm = self.audio.last.bpm or 120
        seconds = beats * 60 / max(60, bpm)
        g = self.governor
        cost = {n: g.LEVELS[g.levels.get(n, 0)] for n in (g.scene, cue.scene)}
        g.set_scene(min(cost, key=cost.get) if g.scene and seconds > 0 else cue.scene)   # start both at what they can hold
        self.engine.go(cue.scene, name, seconds)
        if cue.flash:
            self.flash(cue.flash)
        self.pilot.launched(cue.scene, cue.palette, self.audio.last.energy)
        self.project["last_scene"] = cue.scene

    def _drop_broken(self):
        """The autopilot must not count on visuals that do not work here."""
        for name in self.engine.broken:
            self.pilot.scenes.pop(name, None)
        self.pilot.prepare(self.audio.last.energy or 0.5)

    def skip(self):
        a = self.audio.last
        cue = self.pilot.cue("cut" if a.energy > 0.8 and self.genre.cut_chance > 0.5 else "smooth", a.energy, "user")
        if cue:
            cue.beats = min(cue.beats, 4)
            self.play(cue)

    def play_preset(self, i):
        if i < len(self.genre.presets):
            p = self.genre.presets[i]
            self.launch(p.scene, p, p.palette)

    def flash(self, amount):
        """One white flash. The FX rack's strobe has its own limiter; never add to it."""
        now = time.monotonic()
        busy = max(self.fx_live.get("strobe", 0), self.fx_live.get("invert", 0)) > 0
        if not busy and now - self._last_flash > 1.0:
            self._flash, self._last_flash = min(0.6, amount), now

    def panic(self):
        self.fx_user.clear()
        self.engine.fx.clear()
        self.preset = self.look_index = None
        self.blackout = self.freeze = self.output.pattern = False
        self.pilot.hold = False
        self._flash = 0.0
        self.set_master(1.0)
        self.reset_look()
        self.toast("panic_done")

    # scene knobs, addressed by position so a MIDI knob always does something
    def knob(self, i):
        s = self.engine.current
        return (s, s.params[i]) if s and i < len(s.params) else (None, None)

    def knob_norm(self, i):
        s, q = self.knob(i)
        return (self.base[s.name][q.key] - q.lo) / (q.hi - q.lo) if s else 0.0

    def set_knob_norm(self, i, v):
        s, q = self.knob(i)
        if s:
            self.set_param(q.key, q.lo + (q.hi - q.lo) * v)

    def set_param(self, key, value):
        s = self.engine.current
        self.base[s.name][key] = value
        if self.preset is None:
            self.project["params"].setdefault(s.name, {})[key] = round(value, 4)
            self.project.touch()

    def reset_params(self):
        s = self.engine.current
        if s:
            self.project["params"].pop(s.name, None)
            self.project.touch()
            self.base[s.name] = self._saved_params(s.name)

    # user looks
    def save_look(self, name=None, index=None):
        s = self.engine.current
        if s is None:
            return
        looks = self.project["looks"]
        mult = self.preset.look if self.preset else {}
        fx = {k: max(self.fx_user.get(k, 0), (self.preset.fx if self.preset else {}).get(k, 0)) for k in self.fx_live}
        look = dict(name=name or f"{s.label} {len(looks) + 1}", scene=s.name, palette=self.engine.palette_name,
                    params={k: round(v, 4) for k, v in self.base[s.name].items()},
                    fx={k: round(v, 3) for k, v in fx.items() if v > 0},
                    look={k: round(v * mult.get(k, 1), 4) for k, v in self.project["look"].items()})
        if index is None:
            looks.append(look)
        else:
            looks[index] = look
        self.project.touch()
        self.toast("look_saved", name=look["name"])

    def recall_look(self, i):
        looks = self.project["looks"]
        if i >= len(looks) or looks[i]["scene"] not in self.engine.classes:
            return
        x = looks[i]
        keys = {q.key for q in self.engine.classes[x["scene"]].params}

        def nums(d):
            return {k: float(v) for k, v in d.items() if isinstance(v, (int, float))} if isinstance(d, dict) else {}
        preset = genres.Preset(x["name"], x["scene"], x.get("palette", ""),
                               {k: v for k, v in nums(x.get("params")).items() if k in keys})
        self.project["look"] = {**self.project["look"], **{k: v for k, v in nums(x.get("look")).items() if k in LOOK}}
        self.fx_user = nums(x.get("fx"))
        self.launch(x["scene"], preset, x.get("palette"))
        self.look_index = i

    def delete_look(self, i):
        del self.project["looks"][i]
        self.look_index = None
        self.project.touch()

    # -- per frame ---------------------------------------------------------------------------
    def _guard(self, stage, fn, *args):
        """Run a stage; if it breaks, log it and carry on."""
        try:
            out = fn(*args)
            self._failures.pop(stage, None)
            return out
        except Exception:
            n = self._failures[stage] = self._failures.get(stage, 0) + 1
            if n in (1, 2, 10) or n % 1000 == 0:
                log.exception("%s failed (%d)", stage, n)
            return None

    def _apply(self, dt):
        """Push knobs, presets and autopilot into the engine."""
        e, p = self.engine, self.project
        k = 1 - math.exp(-dt / 0.25)
        mult = self.preset.look if self.preset else {}
        for key, v in p["look"].items():
            self._look[key] += (v * mult.get(key, 1.0) - self._look[key]) * k
        s = e.settings
        for key in ("exposure", "contrast", "saturation", "bloom", "aberration", "vignette", "grain"):
            setattr(s, key, self._look[key])
        e.speed, e.intensity = self._look["speed"], self._look["intensity"]
        self._dark += (float(self.blackout) - self._dark) * (1 - math.exp(-dt / 0.09))
        s.master = p["master"] * (1.0 - self._dark if self._dark < 0.995 else 0.0)
        self._flash *= math.exp(-dt / 0.12)
        s.strobe = self._flash if self._flash > 0.004 else 0.0
        c = p["projector"]
        s.projector = c["amount"] if c["enabled"] else 0.0
        s.proj_gamma, s.proj_saturation, s.proj_crush, s.wall = c["gamma"], c["saturation"], c["crush"], tuple(c["wall"])
        auto, pre = self.pilot.fx(), self.preset.fx if self.preset else {}
        for d in self.fx_defs:
            v = max(self.fx_user.get(d.key, 0.0), pre.get(d.key, 0.0), auto.get(d.key, 0.0))
            self.fx_live[d.key] = v
            e.fx.set(d.key, v)
            e.fx.sync[d.key] = p["fx_sync"]
        for sc in (e.current, e.previous):
            if sc is not None:
                sc.values.update(self.pilot.modulated(sc.name, self.base[sc.name]) if sc is e.current
                                 else self.base[sc.name])

    def _render(self, a, dt):
        e = self.engine
        q = self.governor.update(dt, self.gpu_ms / 1000, self._interval, e.transitioning)
        if not e.transitioning and e.current is not None and self.governor.scene != e.current.name:
            self.governor.set_scene(e.current.name)
        e.quality = q
        if e.size[0] > 1280 and self.governor.exhausted:
            self._lower_resolution()
        if len(self._queries) < 3:                     # read results late, so nothing waits for the GPU
            query = self.ctx.query(time=True)
        else:
            query = self._queries.pop(0)
            self.gpu_ms += (query.elapsed / 1e6 - self.gpu_ms) * 0.2
        with query:
            e.render(a)
        self._queries.append(query)
        if len(e.broken) != self._broken:                    # a visual crashed: the engine switched to another
            self._broken = len(e.broken)
            self.preset = None
            if e.current:
                self.pilot.launched(e.current.name)
            self._drop_broken()

    def _lower_resolution(self):
        """This GPU cannot hold the frame rate at any detail level: 720p from now on."""
        log.info("%s cannot hold %s, using 1280x720", self.gpu_name, self.engine.size)
        width, self.args.res = self.engine.size[0], None
        self.project["output"]["res"] = "720"
        self.apply_output_settings()
        self.governor.rescale(width / 1280)
        self.toast("res_lowered")

    def tick(self):
        """One frame of the show."""
        self._ticking = True
        try:
            now = time.perf_counter()
            self._interval = now - self._t
            dt = min(0.1, max(1e-3, self._interval))
            self._t = now
            self._period += (self._interval - self._period) * min(1.0, dt * 3)
            self.fps = 1 / max(1e-4, self._period)              # of the mean time: averaging 1/dt flatters
            a = self._guard("audio", self.audio.frame, now, dt) or self.audio.recover(dt)
            self._guard("midi", self.midi.poll)
            if not self.freeze:
                cue = self._guard("autopilot", self.pilot.update, a)
                if cue:
                    self._guard("cue", self.play, cue)
                self._guard("apply", self._apply, dt)
                self._guard("render", self._render, a, dt)
                if self._failures.get("render", 0) >= 3:                # not a scene: suspect the FX
                    self.fx_user.clear()
                    self.preset = None
                    self.set_pilot_option("fx", 0.0)
            self._guard("output", self._present)
            self._guard("project", self.project.autosave)
        finally:
            self._ticking = False

    def _present(self):
        glfw, out = self.glfw, self.output
        was = out.is_open
        out.poll()
        if out.is_open and not was:
            self._after_output_open(True)
        from .output import cadence
        # The control window redraws every other frame unless someone is touching it.
        self._ui_skip = not self._ui_skip
        if not self._ui_skip or self.ui.active or not out.is_open:
            t = time.perf_counter()
            self.ui.frame()
            self.ui_ms += ((time.perf_counter() - t) * 1e3 - self.ui_ms) * 0.1
        fps = max(24, self.project["output"]["fps"])
        if out.is_open:                      # vsync paces: the slowest even division of the refresh that reaches fps
            interval, fps = cadence(out.refresh, fps)
            out.set_interval(interval)
        self.governor.budget = 1 / fps
        out.draw(self.engine.output.tex)
        self._pace(fps, out.is_open)

    def _pace(self, fps, vsynced):
        """Sleep to the frame deadline. With vsync the swap already waited, this
        only catches drivers that ignore it (or a hidden window)."""
        period = 1 / (fps * (1.12 if vsynced else 1.0))
        self._deadline = max(self._deadline + period, time.perf_counter() - period)
        wait = self._deadline - time.perf_counter()
        if wait > 0.0005:
            time.sleep(wait)

    def _load_step(self):
        """Compile one scene and warm it up; the splash is drawn in between."""
        if self._to_load:
            name = self._to_load.pop(0)
            self._guard("load", self._warm, name)
        if not self._to_load:
            self._start_show()
        self.ui.splash(1 - len(self._to_load) / max(1, len(self.scene_order)),
                       self.engine.classes[self._to_load[0]].label if self._to_load else "")

    def _warm(self, name):
        from .audio.demo import DemoTrack
        s = self.engine.load(name)
        if s is None:
            return
        self.engine.go(name, seconds=0)
        self.engine.render(DemoTrack().frame(2.0, 1 / 60))
        if name in self.engine.broken:
            return
        s.p.__dict__.update(self.base[name])

    def _start_show(self):
        e = self.engine
        e.current = e.previous = None
        e.flow = 0.0
        self._drop_broken()
        first = self.project["last_scene"]
        if self.project.fresh or first not in e.instances:
            first = self.pilot.next
        if self.project.fresh:
            self.reset_look()
            self.set_palette(self.pilot._pick_palette(first) or self.palettes[0] if first else self.palettes[0])
        if first in e.instances:
            e.go(first, seconds=0)
            self.governor.set_scene(first)
            self.pilot.launched(first, e.palette_name, 0.5)
        if len(self.output.monitors) > 1 and self.project["output"]["auto_open"] or self.args.monitor is not None:
            m = self.output.monitors[min(self.args.monitor, len(self.output.monitors) - 1)] if self.args.monitor is not None else None
            self._after_output_open(self.output.open(m, fullscreen=not self.args.windowed))
        self.midi.start()
        self.ready = True

    # -- input ---------------------------------------------------------------------------------
    def _on_key(self, window, key, _scan, action, mods):
        g = self.glfw
        from .ui.shortcuts import REPEAT
        if action == g.REPEAT and key not in REPEAT:
            return
        self._guard("keys", self.ui.key, window, key, action, mods)

    # -- run --------------------------------------------------------------------------------------
    def run(self):
        g = self.glfw
        with KeepAwake():
            while self.running and not g.window_should_close(self.window):
                g.poll_events()
                if self.ready:
                    self.tick()
                else:
                    self._load_step()
        self.close()

    def close(self):
        g = self.glfw
        w = self.project["window"]
        if self._windowed:                             # remember the window, not the full screen
            w["x"], w["y"], w["w"], w["h"], w["maximized"] = self._windowed
            w["maximized"] = bool(w["maximized"])
        else:
            w["maximized"] = bool(g.get_window_attrib(self.window, g.MAXIMIZED))
        if not w["maximized"] and not self._windowed:
            w["x"], w["y"] = g.get_window_pos(self.window)
            w["w"], w["h"] = g.get_window_size(self.window)
        self.project.save()
        for part in (self.midi.close, self.audio.close, self.output.close, self.ui.close):
            self._guard("close", part)
        g.destroy_window(self.window)
        g.terminate()


# -- command line -------------------------------------------------------------------------------
def _size(text):
    from .output import RESOLUTIONS
    if text.rstrip("p") in RESOLUTIONS:
        return RESOLUTIONS[text.rstrip("p")]
    w, h = text.lower().split("x")
    return int(w), int(h)


def parse_args(argv=None):
    ap = argparse.ArgumentParser(prog="nexum", description="Visuales en directo que siguen la música.")
    ap.add_argument("--audio-test", action="store_true",
                    help="tocar un ritmo, comprobar que se oye y dejar el resultado en audio-test.txt")
    ap.add_argument("--demo", action="store_true", help="usar la pista de demostración en lugar del audio del ordenador")
    ap.add_argument("--windowed", action="store_true", help="ventanas normales, sin pantalla completa")
    ap.add_argument("--monitor", type=int, help="monitor de la salida (0, 1, ...)")
    ap.add_argument("--res", type=_size, help="resolución de render: 720p, 1080p, 1440p o ANCHOxALTO")
    ap.add_argument("--size", type=_size, help="tamaño de la ventana de control, ANCHOxALTO")
    ap.add_argument("--lang", choices=("es", "en"))
    ap.add_argument("--list-audio", action="store_true", help="listar las fuentes de audio y salir")
    ap.add_argument("--smoke-test", type=int, metavar="N", help="renderizar N fotogramas de cada visual y salir")
    ap.add_argument("--self-check", action="store_true", help="comprobar la instalación sin abrir ventanas y salir")
    ap.add_argument("--version", action="version", version=__version__)
    return ap.parse_args(argv)


def list_audio():
    from .audio.capture import AudioInput
    print("auto\tAutomático (recomendado)")
    for s in AudioInput.sources():
        print(f"{s.id}\t{s}{' *' if s.is_default else ''}")
    print(f"{DEMO}\tPista de demostración")


def audio_test(report="audio-test.txt"):
    """The .exe has no console, so the result goes to a file."""
    try:
        from .audio.selftest import run
        ok, text = run()
    except BaseException:
        ok, text = False, traceback.format_exc()
    log.info("audio test %s: %s", "ok" if ok else "FAILED", text)
    print(text)
    Path(report).write_text(text, encoding="utf-8")
    return 0 if ok else 1


def main(argv=None):
    if sys.stdout is None:                     # frozen without a console
        sys.stdout = open(os.devnull, "w")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")
    args = parse_args(argv)
    setup_logging()
    if args.self_check or args.smoke_test:
        from . import checks
        sys.exit(checks.self_check() if args.self_check else checks.smoke_test(args.smoke_test))
    if args.audio_test:
        sys.exit(audio_test())
    if args.list_audio:
        return list_audio()
    try:
        App(args).run()
    except Exception as exc:
        log.exception("fatal")
        text = str(exc)
        if "OpenGL" in text or "GLXBadFBConfig" in text or "context" in text.lower() or "version" in text.lower():
            native_error("No se ha podido iniciar OpenGL 4.1, que este programa necesita para dibujar.\n\n"
                         "Actualiza el controlador de la tarjeta gráfica (NVIDIA, AMD o Intel) desde la web del "
                         "fabricante y vuelve a abrir el programa.\n\nDetalle: " + text)
        else:
            native_error("El programa no ha podido arrancar.\n\n" + traceback.format_exc(limit=1)
                         + f"\nRegistro: {config_dir() / LOG_NAME}")
        sys.exit(1)
