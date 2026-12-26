"""Early preview: one window that listens to the PC and plays the visuals.
The full control interface replaces this file."""
import argparse
import ctypes
import logging
import os
import random
import sys
import time
import traceback
from pathlib import Path

LOG = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "VJVisuals" / "vj.log"
KEYS = """1-9 / flechas: cambiar visual     P: paleta     A: cambio automatico
F: pantalla completa     M: siguiente monitor     J: modo proyector
Espacio: tap tempo     + / -: sensibilidad     B: negro     Esc: salir"""


def fatal(text):
    logging.error(text)
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(0, text, "VJ Visuals", 0x10)
    sys.exit(1)


def self_check():
    from .core.gfx import SHADER_DIR, shader_source
    from .scenes import load_all
    if sys.platform == "win32":   # on Linux this needs a running sound server
        import soundcard  # noqa: F401
    assert len(load_all()) >= 4
    for f in SHADER_DIR.rglob("*"):
        if f.suffix in (".frag", ".vert"):
            shader_source(f.relative_to(SHADER_DIR).as_posix())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-check", action="store_true")
    ap.add_argument("--demo", action="store_true", help="built-in fake track instead of the PC audio")
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--seconds", type=float, default=0, help="quit after N seconds (testing)")
    args = ap.parse_args()
    LOG.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=LOG, filemode="w", level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    if args.self_check:
        try:
            self_check()
        except BaseException:
            Path("self-check.txt").write_text(traceback.format_exc(), encoding="utf-8")
            sys.exit(1)
        sys.exit(0)
    try:
        run(args)
    except Exception as exc:
        logging.exception("fatal")
        fatal(f"VJ Visuals se ha cerrado por un error:\n{exc}\n\nDetalles en {LOG}")


def run(args):
    import glfw
    import moderngl

    from .audio.analyzer import Analyzer
    from .audio.capture import AudioInput
    from .audio.demo import DemoTrack
    from .core.engine import Engine
    from .core.palette import PALETTES

    glfw.init()
    for k, v in ((glfw.CONTEXT_VERSION_MAJOR, 4), (glfw.CONTEXT_VERSION_MINOR, 1),
                 (glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE), (glfw.OPENGL_FORWARD_COMPAT, True)):
        glfw.window_hint(k, v)
    win = glfw.create_window(1280, 720, "VJ Visuals - cargando...", None, None)
    if not win:
        fatal("Tu tarjeta grafica no ofrece OpenGL 4.1. Actualiza sus drivers.")
    glfw.make_context_current(win)
    glfw.swap_interval(1)
    ctx = moderngl.create_context()
    logging.info("GPU %s", ctx.info["GL_RENDERER"])
    engine = Engine(ctx, tuple(int(x) for x in args.res.split("x")))
    show = engine.gfx.fullscreen("post/copy.frag")
    names = []
    for i, n in enumerate(engine.classes):
        glfw.set_window_title(win, f"VJ Visuals - cargando {i + 1}/{len(engine.classes)}")
        glfw.poll_events()
        if engine.load(n):
            names.append(n)
    if not names:
        fatal(f"Ningun visual ha podido cargar. Detalles en {LOG}")

    audio = None if args.demo else AudioInput()
    demo, ana = DemoTrack(), None
    if audio:
        audio.open()
        ana = Analyzer(audio.samplerate)
    st = dict(i=0, auto=True, next=0.0, black=False, box=(100, 100, 1280, 720))

    def go(i, transition=1.5):
        st["i"] = i % len(names)
        s = engine.instances.get(names[st["i"]])
        if s:
            engine.go(s.name, seconds=transition, palette=random.choice(s.palettes or tuple(PALETTES)))
        st["next"] = time.perf_counter() + 30

    def monitor_of_window():
        x, y = glfw.get_window_pos(win)
        for m in glfw.get_monitors():
            mx, my, mw, mh = glfw.get_monitor_workarea(m)
            if mx <= x + 40 < mx + mw and my <= y + 40 < my + mh:
                return m
        return glfw.get_primary_monitor()

    def fullscreen(on):
        if on:
            st["box"] = (*glfw.get_window_pos(win), *glfw.get_window_size(win))
            m = monitor_of_window()
            v = glfw.get_video_mode(m)
            glfw.set_window_monitor(win, m, 0, 0, v.size.width, v.size.height, v.refresh_rate)
            glfw.set_input_mode(win, glfw.CURSOR, glfw.CURSOR_HIDDEN)
        else:
            glfw.set_window_monitor(win, None, *st["box"], 0)
            glfw.set_input_mode(win, glfw.CURSOR, glfw.CURSOR_NORMAL)
        glfw.swap_interval(1)

    def key(_w, k, _sc, action, _mods):
        if action != glfw.PRESS:
            return
        full = bool(glfw.get_window_monitor(win))
        if glfw.KEY_1 <= k <= glfw.KEY_9:
            if k - glfw.KEY_1 < len(names):
                go(k - glfw.KEY_1, 0.6)
        elif k in (glfw.KEY_RIGHT, glfw.KEY_ENTER):
            go(st["i"] + 1)
        elif k == glfw.KEY_LEFT:
            go(st["i"] - 1)
        elif k == glfw.KEY_P:
            pals = list(PALETTES)
            engine.set_palette(pals[(pals.index(engine.palette_name) + 1) % len(pals)])
        elif k == glfw.KEY_A:
            st["auto"] = not st["auto"]
        elif k == glfw.KEY_J:
            engine.settings.projector = 0.0 if engine.settings.projector else 1.0
        elif k == glfw.KEY_B:
            st["black"] = not st["black"]
        elif k == glfw.KEY_SPACE and ana:
            ana.tap()
        elif k in (glfw.KEY_EQUAL, glfw.KEY_KP_ADD, glfw.KEY_RIGHT_BRACKET):
            engine.intensity = min(2.0, engine.intensity + 0.1)
        elif k in (glfw.KEY_MINUS, glfw.KEY_KP_SUBTRACT, glfw.KEY_SLASH):
            engine.intensity = max(0.2, engine.intensity - 0.1)
        elif k == glfw.KEY_F:
            fullscreen(not full)
        elif k == glfw.KEY_M:
            ms = glfw.get_monitors()
            if full:
                fullscreen(False)
            cur = [glfw.get_monitor_name(m) for m in ms].index(glfw.get_monitor_name(monitor_of_window()))
            x, y, *_ = glfw.get_monitor_workarea(ms[(cur + 1) % len(ms)])
            glfw.set_window_pos(win, x + 80, y + 80)
            if full:
                fullscreen(True)
        elif k == glfw.KEY_ESCAPE:
            fullscreen(False) if full else glfw.set_window_should_close(win, True)

    glfw.set_key_callback(win, key)
    go(names.index("ferrofluid") if "ferrofluid" in names else 0, 0)
    start = last = time.perf_counter()
    avg, title, settle = 1 / 60, 0.0, start + 3
    while not glfw.window_should_close(win):
        glfw.poll_events()
        now = time.perf_counter()
        dt, last = min(0.1, now - last), now
        if audio:
            ana.push(audio.read())
            frame = ana.frame(now - start, dt)
        else:
            frame = demo.frame(now - start, dt)
        if frame.drop > 0.97 and st["auto"] and now > st["next"] - 22:
            go(st["i"] + 1, 0.15)
        elif st["auto"] and now > st["next"] and frame.beat and frame.bar_phase < 0.1:
            go(st["i"] + 1, 2.0)
        engine.settings.master += ((0.0 if st["black"] else 1.0) - engine.settings.master) * min(1, dt * 6)
        engine.render(frame)
        # keep it fluid: lower the internal resolution while the GPU cannot hold ~50 fps
        avg += (dt - avg) * 0.04
        if now > settle:
            if avg > 1 / 48 and engine.quality > 0.45:
                engine.quality, settle = round(engine.quality - 0.1, 2), now + 2
            elif avg < 1 / 57 and engine.quality < 1.0 and not engine.transitioning:
                engine.quality, settle = round(engine.quality + 0.05, 2), now + 8
        w, h = glfw.get_framebuffer_size(win)
        if w and h:
            ctx.screen.viewport = (0, 0, w, h)
            ctx.screen.use()
            ctx.clear()
            k = min(w / engine.size[0], h / engine.size[1])
            vw, vh = int(engine.size[0] * k), int(engine.size[1] * k)
            ctx.screen.viewport = ((w - vw) // 2, (h - vh) // 2, vw, vh)
            show.tex(u_src=engine.output).run(ctx.screen)
        glfw.swap_buffers(win)
        if now > title:
            title = now + 0.5
            src = audio.status if audio else "Demo"
            cur = engine.current.label if engine.current else "-"
            glfw.set_window_title(win, f"VJ Visuals (previa)  |  {cur}  |  {frame.bpm:.0f} BPM  |  {src}  |  "
                                       f"{1 / avg:.0f} fps, calidad {engine.quality:.0%}  |  auto {'si' if st['auto'] else 'no'}")
        if args.seconds and now - start > args.seconds:
            break
    if audio:
        audio.close()
    glfw.terminate()
