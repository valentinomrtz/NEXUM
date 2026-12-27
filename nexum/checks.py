"""Command-line health checks: `--self-check` (no GPU needed, runs on the
packaged program in CI) and `--smoke-test N` (renders everything)."""
import importlib
import logging
import pkgutil
import sys
import traceback
from pathlib import Path

log = logging.getLogger("vj.check")


def self_check(report="self-check.txt"):
    """Everything importable and every file in place. Returns the exit code."""
    problems, notes = [], []

    def check(what, fn):
        try:
            return fn()
        except BaseException as exc:                   # an import may even call sys.exit
            problems.append(f"{what}: {type(exc).__name__}: {exc}\n{traceback.format_exc(limit=-3)}")

    def need(path):
        if not path.exists():
            raise FileNotFoundError(path)

    def shaders():
        from .core.gfx import SHADER_DIR, shader_source
        files = [p for p in SHADER_DIR.rglob("*") if p.suffix in (".frag", ".vert", ".geom", ".tesc", ".tese", ".glsl")]
        if len(files) < 20:
            raise FileNotFoundError(f"only {len(files)} shaders in {SHADER_DIR}")
        for f in files:
            check(f"shader {f.name}", lambda f=f: shader_source(f.relative_to(SHADER_DIR).as_posix()))
        notes.append(f"{len(files)} shaders")

    def scenes():
        from .scenes import load_all
        found = load_all()
        if not found:
            raise RuntimeError("no scenes found")
        notes.append(f"{len(found)} scenes: {', '.join(found)}")
        from .core.palette import PALETTES
        from .ui import theme
        for name, cls in found.items():
            lo, hi = cls.energy
            assert cls.label and cls.category and 0 <= lo < hi <= 1, f"{name}: bad metadata"
            assert all(p in PALETTES for p in cls.palettes), f"{name}: unknown palette"
            if not (theme.THUMBS / f"{name}.jpg").exists():
                notes.append(f"no thumbnail for {name}")

    def soundcard():
        """On Linux importing it needs a running sound server, which CI does not have."""
        from .audio.capture import _Com, _sc
        try:
            with _Com():                               # as the capture threads do
                _sc()
        except Exception as exc:
            if sys.platform != "linux" or "ModuleNotFound" in str(exc):
                raise
            notes.append(f"soundcard is installed but the audio system did not answer: {exc}")

    for lib in ("numpy", "glfw", "moderngl", "glcontext", "imgui_bundle", "rtmidi", "PIL.Image", "PIL.JpegImagePlugin"):
        check(lib, lambda lib=lib: importlib.import_module(lib))
    check("soundcard", soundcard)
    package = importlib.import_module(__package__)
    for m in pkgutil.walk_packages(package.__path__, __package__ + "."):
        check(m.name, lambda m=m: importlib.import_module(m.name))
    check("shaders", shaders)
    check("scenes", scenes)

    def assets():
        from .ui import theme
        for p in (theme.FONT_REGULAR, theme.FONT_BOLD, theme.FONT_ICONS, theme.THUMBS):
            check(p.name, lambda p=p: need(p))
    check("assets", assets)

    text = "\n".join(["SELF-CHECK " + ("FAILED" if problems else "OK"), *notes, *problems])
    (log.error if problems else log.info)("%s", text)
    print(text)
    if problems or getattr(sys, "frozen", False):
        try:
            Path(report).write_text(text + "\n", encoding="utf-8")
        except OSError:
            log.exception("cannot write %s", report)
    return 1 if problems else 0


def smoke_test(frames, size=(320, 180)):
    """Render `frames` frames of every scene across a breakdown, a build-up and a
    drop, then every effect and transition. Returns the exit code."""
    import glfw
    import moderngl
    import numpy as np

    from .audio.demo import DemoTrack
    from .core.engine import Engine
    from .core.fx import FX
    if not glfw.init():
        print("GLFW could not start")
        return 1
    for hint, v in ((glfw.CONTEXT_VERSION_MAJOR, 4), (glfw.CONTEXT_VERSION_MINOR, 1), (glfw.VISIBLE, False),
                    (glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE), (glfw.OPENGL_FORWARD_COMPAT, True)):
        glfw.window_hint(hint, v)
    win = glfw.create_window(64, 64, "smoke", None, None)
    if not win:
        print("OpenGL 4.1 is not available")
        return 1
    glfw.make_context_current(win)
    engine, track, bad = Engine(moderngl.create_context(), size), DemoTrack(), []
    ctx = engine.ctx

    def run(label, t0, n, step=1 / 30):
        for i in range(n):
            engine.render(track.frame(t0 + i * step, step))
        err = ctx.error
        if err != "GL_NO_ERROR":
            bad.append(f"{label}: {err}")
        px = np.frombuffer(engine.output.fbo.read(components=3, alignment=1), "u1")
        return float(px.mean())

    for name in engine.classes:
        engine.go(name, seconds=0)
        light = max(run(name, t, max(1, frames // 4)) for t in (3.0, 11.0, 16.5, 18.0)) if name not in engine.broken else 0
        if name in engine.broken:
            bad.append(f"{name}: {engine.broken[name]}")
        elif light < 1.0:
            bad.append(f"{name}: black picture")
        print(f"{'FAIL' if name in engine.broken else 'ok  '} {name}  mean {light:.0f}")
    alive = [n for n in engine.classes if n not in engine.broken]
    if alive:
        for d in FX:
            engine.fx.clear()
            engine.fx.set(d.key, 0.8)
            try:
                run(f"fx {d.key}", 20.0, 3)
            except Exception as exc:
                bad.append(f"fx {d.key}: {exc}")
        engine.fx.clear()
        for i, t in enumerate(engine.transitions.NAMES):
            engine.go(alive[i % len(alive)], t, seconds=0.2)
            try:
                run(f"transition {t}", 20.0, 4)
            except Exception as exc:
                bad.append(f"transition {t}: {exc}")
        bad += [f"{n}: {e}" for n, e in engine.broken.items() if not any(b.startswith(n) for b in bad)]
    print("\n".join(["SMOKE TEST " + ("FAILED" if bad else "OK"), *bad]))
    glfw.terminate()
    return 1 if bad else 0
