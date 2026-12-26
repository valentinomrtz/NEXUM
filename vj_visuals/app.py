"""Preview: one window that listens to the PC and plays the visuals, with a
settings panel on top. The full control interface replaces this file."""
import argparse
import ctypes
import json
import logging
import os
import random
import sys
import time
import traceback
from dataclasses import asdict
from pathlib import Path

HOME = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "VJVisuals"
LOG, SETTINGS = HOME / "vj.log", HOME / "previa.json"
log = logging.getLogger("vj")


def fatal(text):
    log.error(text)
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(0, text, "VJ Visuals", 0x10)
    sys.exit(1)


def self_check():
    from .core.gfx import SHADER_DIR, shader_source
    from .panel import FONT
    from .scenes import load_all
    if sys.platform == "win32":   # on Linux this needs a running sound server
        from .audio.capture import _Com, _sc
        with _Com():              # as the capture threads do
            _sc()
    assert len(load_all()) >= 4 and FONT.exists()
    for f in SHADER_DIR.rglob("*"):
        if f.suffix in (".frag", ".vert"):
            shader_source(f.relative_to(SHADER_DIR).as_posix())


def report(name, check):
    """Run a check and leave its result in a file (the .exe has no console)."""
    try:
        ok, text = check()
    except BaseException:
        ok, text = False, traceback.format_exc()
    Path(name).write_text(text, encoding="utf-8")
    sys.exit(0 if ok else 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-check", action="store_true")
    ap.add_argument("--audio-test", action="store_true", help="play a beat and check that it is heard")
    ap.add_argument("--demo", action="store_true", help="built-in fake track instead of the PC audio")
    ap.add_argument("--res", default="")
    ap.add_argument("--seconds", type=float, default=0, help="quit after N seconds (testing)")
    ap.add_argument("--shot", default="", help="save the window to this file before quitting (testing)")
    args = ap.parse_args()
    HOME.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=LOG, filemode="w", level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    if args.self_check:
        report("self-check.txt", lambda: (self_check(), (True, "ok"))[1])
    if args.audio_test:
        from .audio.selftest import run
        report("audio-test.txt", run)
    try:
        App(args).run()
    except Exception as exc:
        log.exception("fatal")
        fatal(f"VJ Visuals se ha cerrado por un error:\n{exc}\n\nDetalles en {LOG}")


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


class App:
    def __init__(self, args):
        import glfw
        import moderngl

        from .audio.analyzer import Analyzer
        from .audio.capture import AudioInput
        from .audio.demo import DemoTrack
        from .audio.frame import AudioFrame
        from .audio.tone import Tone
        from .core.engine import Engine
        from .governor import Governor
        from .panel import Panel

        self.args, self.glfw = args, glfw
        prefer_fast_gpu()
        try:
            self.saved = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.saved = {}
        glfw.init()
        for k, v in ((glfw.CONTEXT_VERSION_MAJOR, 4), (glfw.CONTEXT_VERSION_MINOR, 1),
                     (glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE), (glfw.OPENGL_FORWARD_COMPAT, True)):
            glfw.window_hint(k, v)
        self.win = win = glfw.create_window(1280, 720, "VJ Visuals - cargando...", None, None)
        if not win:
            fatal("Tu tarjeta gráfica no ofrece OpenGL 4.1. Actualiza sus controladores.")
        glfw.make_context_current(win)
        glfw.swap_interval(1)
        self.ctx = ctx = moderngl.create_context()
        self.gpu_name = ctx.info["GL_RENDERER"]
        log.info("GPU %s | %s", self.gpu_name, ctx.info["GL_VERSION"])
        res = args.res or self.saved.get("res", "1600x900")
        self.engine = e = Engine(ctx, tuple(int(x) for x in res.split("x")))
        self.show = e.gfx.fullscreen("post/copy.frag")
        self.names = []
        for i, n in enumerate(e.classes):
            glfw.set_window_title(win, f"VJ Visuals - cargando {i + 1}/{len(e.classes)}")
            glfw.poll_events()
            if e.load(n):
                self.names.append(n)
        if not self.names:
            fatal(f"Ningún visual ha podido cargar. Detalles en {LOG}")
        self.governor, self.gpu_ms, self.fps = Governor(60), 0.0, 60.0
        self._queries = []
        known = {k: v for k, v in self.saved.get("tone", {}).items() if k in Tone.__dataclass_fields__}
        self.tone, self.frame = Tone(**known), AudioFrame()
        self.demo, self.track = args.demo, DemoTrack()
        self.audio = AudioInput()
        self.analyzer = Analyzer(self.audio.samplerate)
        self.source = self.saved.get("source")
        if not args.demo:
            self.audio.open(self.source)
        self.index, self.auto, self.next, self.black, self.box = 0, True, 0.0, False, (100, 100, 1280, 720)
        self.panel = Panel(ctx, win, max(1.0, glfw.get_window_content_scale(win)[0]))
        ui = self.panel.ui
        glfw.set_key_callback(win, self._key)
        glfw.set_cursor_pos_callback(win, lambda _w, x, y: ui.on_mouse_pos(x, y))
        glfw.set_mouse_button_callback(win, lambda _w, b, a, _m: self._click(b, a))
        glfw.set_scroll_callback(win, lambda _w, x, y: ui.on_scroll(x, y))

    # -- commands -------------------------------------------------------------
    def set_source(self, source_id):
        self.demo, self.source = False, source_id
        self.analyzer = type(self.analyzer)(self.audio.samplerate)
        self.audio.open(source_id)
        self.save()

    def set_resolution(self, size):
        self.engine.resize(size)
        self.governor.levels.clear()
        self.save()

    def save(self):
        data = dict(source=self.source, tone=asdict(self.tone), res="{}x{}".format(*self.engine.size))
        try:
            tmp = SETTINGS.with_suffix(".tmp")
            tmp.write_text(json.dumps(data), encoding="utf-8")
            tmp.replace(SETTINGS)
        except OSError:
            log.exception("cannot save the settings")

    def go(self, i, seconds=1.5):
        from .core.palette import PALETTES
        self.index = i % len(self.names)
        s = self.engine.instances.get(self.names[self.index])
        if s:
            self.engine.go(s.name, seconds=seconds, palette=random.choice(s.palettes or tuple(PALETTES)))
        self.next = time.perf_counter() + 30

    def _monitor(self):
        g = self.glfw
        x, y = g.get_window_pos(self.win)
        for m in g.get_monitors():
            mx, my, mw, mh = g.get_monitor_workarea(m)
            if mx <= x + 40 < mx + mw and my <= y + 40 < my + mh:
                return m
        return g.get_primary_monitor()

    def fullscreen(self, on):
        g = self.glfw
        if on:
            self.box = (*g.get_window_pos(self.win), *g.get_window_size(self.win))
            m = self._monitor()
            v = g.get_video_mode(m)
            g.set_window_monitor(self.win, m, 0, 0, v.size.width, v.size.height, v.refresh_rate)
        else:
            g.set_window_monitor(self.win, None, *self.box, 0)
        g.swap_interval(1)
        self.show_panel(not on)

    def show_panel(self, on):
        g = self.glfw
        self.panel.visible = on
        hide = not on and g.get_window_monitor(self.win)
        g.set_input_mode(self.win, g.CURSOR, g.CURSOR_HIDDEN if hide else g.CURSOR_NORMAL)

    def _click(self, button, action):
        if self.panel.visible:
            self.panel.ui.on_mouse_button(button, action == self.glfw.PRESS)
        elif action == self.glfw.PRESS:
            self.show_panel(True)

    def _key(self, _w, k, _sc, action, mods):
        g = self.glfw
        if action != g.PRESS:
            return
        full = bool(g.get_window_monitor(self.win))
        if g.KEY_1 <= k <= g.KEY_9:
            if k - g.KEY_1 < len(self.names):
                self.go(k - g.KEY_1, 0.6)
        elif k == g.KEY_TAB:
            self.show_panel(not self.panel.visible)
        elif k in (g.KEY_RIGHT, g.KEY_ENTER):
            self.go(self.index + 1)
        elif k == g.KEY_LEFT:
            self.go(self.index - 1)
        elif k == g.KEY_P:
            from .core.palette import PALETTES
            pals = list(PALETTES)
            self.engine.set_palette(pals[(pals.index(self.engine.palette_name) + 1) % len(pals)])
        elif k == g.KEY_A:
            self.auto = not self.auto
        elif k == g.KEY_J:
            self.engine.settings.projector = 0.0 if self.engine.settings.projector else 1.0
        elif k == g.KEY_B:
            self.black = not self.black
        elif k == g.KEY_SPACE:
            self.analyzer.tap()
        elif k in (g.KEY_EQUAL, g.KEY_KP_ADD, g.KEY_RIGHT_BRACKET):
            self.tone.overall = min(3.0, self.tone.overall + 0.1)
        elif k in (g.KEY_MINUS, g.KEY_KP_SUBTRACT, g.KEY_SLASH):
            self.tone.overall = max(0.0, self.tone.overall - 0.1)
        elif k == g.KEY_F:
            self.fullscreen(not full)
        elif k == g.KEY_M:
            ms = g.get_monitors()
            if full:
                self.fullscreen(False)
            here = [g.get_monitor_pos(m) for m in ms].index(g.get_monitor_pos(self._monitor()))
            x, y, *_ = g.get_monitor_workarea(ms[(here + 1) % len(ms)])
            g.set_window_pos(self.win, x + 80, y + 80)
            if full:
                self.fullscreen(True)
        elif k == g.KEY_ESCAPE:
            self.fullscreen(False) if full else g.set_window_should_close(self.win, True)

    # -- loop -------------------------------------------------------------------
    def _render(self, dt):
        """Render at the detail this scene can afford, from the measured GPU time."""
        e, gov = self.engine, self.governor
        q = gov.update(dt, self.gpu_ms / 1000, dt, e.transitioning)
        if e.current is not None and not e.transitioning:
            gov.set_scene(e.current.name)
            if e.size[0] > 1280 and gov.levels.get(gov.scene, 0) == len(gov.LEVELS) - 1 and gov.cost > 1.1:
                log.info("the GPU cannot hold %s, using 1280x720", e.size)
                self.set_resolution((1280, 720))
        e.quality = q
        # read each timer a few frames late, so nothing waits for the GPU
        query = self._queries.pop(0) if len(self._queries) >= 4 else None
        if query is None:
            query = self.ctx.query(time=True)
        else:
            self.gpu_ms += (query.elapsed / 1e6 - self.gpu_ms) * 0.2
        with query:
            e.render(self.frame)
        self._queries.append(query)

    def _present(self):
        w, h = self.glfw.get_framebuffer_size(self.win)
        if not (w and h):
            time.sleep(0.02)
            return
        e, scr = self.engine, self.ctx.screen
        scr.viewport = (0, 0, w, h)
        scr.use()
        scr.clear()
        k = min(w / e.size[0], h / e.size[1])
        vw, vh = int(e.size[0] * k), int(e.size[1] * k)
        scr.viewport = ((w - vw) // 2, (h - vh) // 2, vw, vh)
        self.show.tex(u_src=e.output).run(scr)
        self.panel.draw(self)

    def run(self):
        glfw, e = self.glfw, self.engine
        self.go(self.names.index("ferrofluid") if "ferrofluid" in self.names else 0, 0)
        start = last = time.perf_counter()
        title, period = start, 1 / 60
        while not glfw.window_should_close(self.win):
            glfw.poll_events()
            now = time.perf_counter()
            dt, last = min(0.1, max(1e-3, now - last)), now
            if self.demo:
                f = self.track.frame(now - start, dt)
            else:
                self.analyzer.push(self.audio.read())
                f = self.analyzer.frame(now - start, dt)
            self.frame = f = self.tone.apply(f)
            if self.auto and f.drop > 0.97 and now > self.next - 22:
                self.go(self.index + 1, 0.15)
            elif self.auto and now > self.next and f.beat and f.bar_phase < 0.1:
                self.go(self.index + 1, 2.0)
            e.settings.master += ((0.0 if self.black else 1.0) - e.settings.master) * min(1, dt * 6)
            self._render(dt)
            self._present()
            done = self.args.seconds and now - start > self.args.seconds
            if done and self.args.shot:
                w, h = glfw.get_framebuffer_size(self.win)
                Path(self.args.shot).write_bytes(b"P6 %d %d 255\n" % (w, h) + self.ctx.screen.read(viewport=(0, 0, w, h)))
            glfw.swap_buffers(self.win)
            period += (dt - period) * min(1.0, dt * 3)
            self.fps = 1 / period
            if now > title:
                title = now + 0.5
                name = e.current.label if e.current else "-"
                glfw.set_window_title(self.win, f"VJ Visuals (previa)  |  {name}  |  {f.bpm:.0f} BPM  |  "
                                                f"{self.fps:.0f} fps, detalle {e.quality:.0%}  |  Tab: panel")
            if done:
                break
        self.save()
        self.panel.close()
        self.audio.close()
        glfw.terminate()
