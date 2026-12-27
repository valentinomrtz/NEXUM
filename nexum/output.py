"""The projector window: monitor choice, keystone, test pattern, and the
quality governor that keeps the frame rate."""
import logging
import time

import glfw
import moderngl
import numpy as np

from . import brand
from .core.gfx import Gfx

log = logging.getLogger("vj.output")
RESOLUTIONS = {"720": (1280, 720), "900": (1600, 900), "1080": (1920, 1080), "1440": (2560, 1440)}   # + "output"
SQUARE = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]      # corners: bottom-left, then anticlockwise

_PATTERN = """
in vec2 v_uv; out vec4 o; uniform vec2 u_px; uniform int u_corner;
float line(vec2 d, float w) { return 1. - smoothstep(w - 1., w + 1., min(d.x, d.y)); }
void main() {
    vec2 p = v_uv * u_px, c = p - u_px * .5;
    float cell = u_px.y / 9.;
    vec2 g = abs(mod(c + cell * .5, cell) - cell * .5);
    float m = line(g, 1.) * .28;
    m = max(m, line(abs(c), 1.5) * .9);
    m = max(m, 1. - smoothstep(1., 3., abs(length(c) - u_px.y * .42)));
    m = max(m, line(min(p, u_px - p), 5.));
    vec2 d1 = abs(c.xx * vec2(u_px.y / u_px.x) - vec2(1, -1) * c.yy);
    m = max(m, line(d1, 1.) * .35);
    vec3 col = vec3(m);
    vec2 cs[4] = vec2[4](vec2(0), vec2(1, 0), vec2(1), vec2(0, 1));
    for (int i = 0; i < 4; i++) {
        vec2 q = abs(p - cs[i] * u_px);
        float r = cell * (i == u_corner ? .9 : .45);
        if (max(q.x, q.y) < r) col = mix(col, i == u_corner ? vec3(.78, .94, .29) : vec3(.55), .85);
    }
    float bar = (v_uv.y > .12 && v_uv.y < .2 && abs(v_uv.x - .5) < .3) ? 1. : 0.;   // grey ramp
    col = mix(col, vec3(floor((v_uv.x - .2) / .6 * 11.) / 10.), bar);
    o = vec4(col, 1.);
}
"""


def homography(corners):
    """3x3 matrix taking a point of the output (0..1, y up) to picture uv,
    when the picture's corners sit at `corners`. None if degenerate."""
    a, b = [], []
    for (u, v), (x, y) in zip(SQUARE, corners):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    try:
        h = np.append(np.linalg.solve(np.array(a, float), np.array(b, float)), 1.0).reshape(3, 3)
    except np.linalg.LinAlgError:
        return None
    c = np.array([np.mean([p[0] for p in corners]), np.mean([p[1] for p in corners]), 1.0])
    return h if (h @ c)[2] > 0 else -h


def convex(corners, eps=1e-3):
    """Usable quad: convex, not folded, not flat."""
    s = []
    for i in range(4):
        (ax, ay), (bx, by), (cx, cy) = corners[i], corners[(i + 1) % 4], corners[(i + 2) % 4]
        s.append((bx - ax) * (cy - by) - (by - ay) * (cx - bx))
    return all(v > eps for v in s)


def monitors():
    """[(name, handle, (x, y, w, h), refresh)], primary first."""
    out = []
    for m in glfw.get_monitors() or []:
        try:
            x, y = glfw.get_monitor_pos(m)
            mode = glfw.get_video_mode(m)
            name = glfw.get_monitor_name(m)
            name = name.decode(errors="replace") if isinstance(name, bytes) else name
            out.append((name, m, (x, y, mode.size.width, mode.size.height), mode.refresh_rate))
        except Exception:
            log.exception("monitor query failed")
    return out


class OutputWindow:
    """Borderless window on the projector. Shares GL objects with `main`."""

    def __init__(self, main, settings, on_key=None, notify=lambda *a, **k: None):
        self.main, self.settings, self.on_key, self.notify = main, settings, on_key, notify
        self.window = self.ctx = self.monitor = None
        self.fullscreen = False
        self.pattern, self.corner = False, -1        # test pattern, highlighted corner
        self.monitors, self._next_poll = monitors(), 0.0
        self._lost = False
        self._seen = len(self.monitors)
        self._tex = None
        self.interval = 1

    @property
    def is_open(self):
        return self.window is not None

    def projector(self):
        """The monitor to use: the saved one, else the first that is not the
        one with the control window."""
        saved = [m for m in self.monitors if m[0] == self.settings["monitor"]]
        if saved:
            return saved[0]
        others = [m for m in self.monitors if m is not self.home()]
        return (others or self.monitors or [None])[0]

    def home(self):
        """Monitor showing the control window."""
        try:
            x, y = glfw.get_window_pos(self.main)
            w, h = glfw.get_window_size(self.main)
        except Exception:
            return self.monitors[0] if self.monitors else None
        cx, cy = x + w // 2, y + h // 2
        for m in self.monitors:
            mx, my, mw, mh = m[2]
            if mx <= cx < mx + mw and my <= cy < my + mh:
                return m
        return self.monitors[0] if self.monitors else None

    # -- open / close ------------------------------------------------------------
    def open(self, monitor=None, fullscreen=True):
        self.close()
        monitor = monitor or self.projector()
        if monitor is None:
            return False
        x, y, w, h = monitor[2]
        alone = monitor is self.home() or monitor == self.home()
        if not fullscreen:
            x, y, w, h = x + w // 6, y + h // 6, w * 2 // 3, w * 2 // 3 * 9 // 16
        try:
            glfw.window_hint(glfw.DECORATED, not fullscreen)
            glfw.window_hint(glfw.AUTO_ICONIFY, False)
            glfw.window_hint(glfw.FLOATING, fullscreen and not alone)
            glfw.window_hint(glfw.FOCUS_ON_SHOW, bool(alone))
            glfw.window_hint(glfw.VISIBLE, False)
            glfw.window_hint(glfw.RESIZABLE, True)
            win = glfw.create_window(max(64, w), max(64, h), "NEXUM · Salida", None, self.main)
            if not win:
                raise RuntimeError("window could not be created")
            self.window = win
            brand.set_icon(glfw, win)
            glfw.set_window_pos(win, x, y)
            if fullscreen:
                glfw.set_input_mode(win, glfw.CURSOR, glfw.CURSOR_HIDDEN)
            if self.on_key:
                glfw.set_key_callback(win, self.on_key)
            glfw.set_window_close_callback(win, lambda _w: self._closing())
            glfw.show_window(win)
            if fullscreen:                       # some window managers move or resize on show
                glfw.set_window_pos(win, x, y)
                glfw.set_window_size(win, w, h)
            glfw.make_context_current(win)
            self.interval = 1
            glfw.swap_interval(1)
            self.ctx = moderngl.create_context()
            self._gfx = Gfx(self.ctx)
            self._blit = self._gfx.fullscreen("post/output.frag")
            self._grid = self._gfx.fullscreen(_PATTERN)
            self._grid_target = self._gfx.target((1920, 1080), dtype="f1")
            self._tex = None
            self.monitor, self.fullscreen, self._lost = monitor, fullscreen, False
            log.info("output on %s %s fullscreen=%s", monitor[0], monitor[2], fullscreen)
            return True
        except Exception:
            log.exception("output window failed")
            self.close()
            return False
        finally:
            glfw.default_window_hints()
            glfw.make_context_current(self.main)

    def _closing(self):
        glfw.set_window_should_close(self.window, False)
        self._want_close = True

    _want_close = False

    def close(self):
        win, self.window, self._want_close = self.window, None, False
        if win:
            self.ctx = self._tex = self._gfx = self._blit = self._grid = self._grid_target = None
            glfw.destroy_window(win)
            glfw.make_context_current(self.main)

    def toggle(self, fullscreen=True):
        if self.is_open:
            self.close()
            return False
        return self.open(fullscreen=fullscreen)

    def poll(self):
        """Hot-plug. Called every frame, looks once a second."""
        if self._want_close:
            self.close()
        now = time.monotonic()
        if now < self._next_poll:
            return
        self._next_poll = now + 1.0
        self.monitors = monitors()
        n = len(self.monitors)
        names = {(m[0], m[2]) for m in self.monitors}
        if self.is_open and self.fullscreen and (self.monitor[0], self.monitor[2]) not in names:
            same = [m for m in self.monitors if m[0] == self.monitor[0]]
            if same:                                       # resolution changed
                self.open(same[0])
            else:
                self._lost = True
                self.close()
                self.notify("projector_lost", warn=True)
        elif n > self._seen and not self.is_open and (self._lost or self.settings["auto_open"]):
            if self.open():
                self.notify("projector_found")
        self._seen = n

    # -- drawing --------------------------------------------------------------------
    @property
    def size(self):
        return glfw.get_framebuffer_size(self.window) if self.window else (0, 0)

    @property
    def refresh(self):
        return (self.monitor[3] or 60) if self.monitor and self.fullscreen else 60

    def draw(self, tex):
        """Show the engine's texture. Leaves the main context current.
        Returns True when the swap was presented (and may have waited for vsync)."""
        if not self.window:
            return False
        w, h = glfw.get_framebuffer_size(self.window)
        if w < 1 or h < 1 or glfw.get_window_attrib(self.window, glfw.ICONIFIED):
            return False
        s = self.settings
        try:
            glfw.make_context_current(self.window)
            ctx = self.ctx
            if self.pattern:
                self._grid.run(self._grid_target, u_px=self._grid_target.size, u_corner=self.corner)
                src = self._grid_target.tex
            else:
                key = (tex.glo, tex.size)
                if self._tex is None or self._tex[0] != key:
                    ext = ctx.external_texture(tex.glo, tex.size, tex.components, 0, tex.dtype)
                    ext.filter = (moderngl.LINEAR, moderngl.LINEAR)
                    ext.repeat_x = ext.repeat_y = False
                    self._tex = (key, ext)
                src = self._tex[1]
            m = homography(s["corners"])
            scr = ctx.screen
            scr.use()
            scr.viewport = (0, 0, w, h)
            scr.clear()
            flip = (0.0, 0.0) if self.pattern else (float(s["flip_x"]), float(s["flip_y"]))
            self._blit.tex(u_src=src).run(scr, u_warp=np.eye(3) if m is None else m, u_flip=flip,
                                          u_feather=0.0 if self.pattern else s["feather"])
            self._gfx.collect()
            glfw.swap_buffers(self.window)
            return True
        except Exception:
            log.exception("output draw failed")
            self.close()
            return False
        finally:
            glfw.make_context_current(self.main)

    def set_interval(self, n):
        if self.window and n != self.interval:
            glfw.make_context_current(self.window)
            glfw.swap_interval(n)
            self.interval = n
            glfw.make_context_current(self.main)


def cadence(refresh, fps):
    """(swap interval, real fps): the slowest even division of the monitor's
    refresh that still reaches `fps`."""
    n = max(1, int(refresh / fps + 0.05))
    return n, refresh / n


class Governor:
    """Chooses engine.quality from measured GPU time.

    Drops quickly when the budget is blown, climbs back slowly, and waits
    longer after every climb that turned out to be too much. Remembers what
    each scene can afford, so a heavy scene starts at the right quality."""
    LEVELS = (1.0, 0.85, 0.72, 0.6, 0.5, 0.42, 0.35)

    def __init__(self, fps=60, enabled=True, ceiling=1.0):
        self.enabled, self.ceiling = enabled, ceiling
        self.budget = 1.0 / fps
        self.levels = {}                # scene -> index
        self.scene = None
        self.cost = 0.0                 # smoothed load, 1 = whole frame
        self._over = self._under = self._cool = 0.0
        self._patience = {}
        self._last_up = {}
        self._clock = 0.0

    @property
    def quality(self):
        return min(self.ceiling, self.LEVELS[self.levels.get(self.scene, 0)] if self.enabled else 1.0)

    @property
    def exhausted(self):
        """Already at the lowest level and still too slow."""
        return (self.enabled and self.levels.get(self.scene, 0) == len(self.LEVELS) - 1 and self.cost > 1.1
                and self._over > 0.6)

    def rescale(self, ratio):
        """The full size became `ratio` times smaller: keep every scene's pixel count."""
        for name, i in self.levels.items():
            want = self.LEVELS[i] * ratio
            self.levels[name] = next((j for j, q in enumerate(self.LEVELS) if q <= want + 1e-6), len(self.LEVELS) - 1)
        self._reset()

    def set_scene(self, name):
        if name != self.scene:
            self.scene, self._over, self._under, self._cool = name, 0.0, 0.0, 0.8
            self.cost = 0.0

    def update(self, dt, gpu, interval, busy=False):
        """gpu: seconds of GPU work; interval: seconds since the last frame;
        busy: two scenes are rendering (do not judge)."""
        self._clock += dt
        if not self.enabled or self.scene is None:
            return self.quality
        load = gpu / (self.budget * 0.85)
        if load > 0.55 and interval > self.budget * 1.25:      # late frames, and the GPU is a suspect
            load = max(load, interval / self.budget - 0.1)
        self.cost = load if self.cost == 0 else self.cost + (load - self.cost) * min(1.0, dt * 6)
        self._cool = max(0.0, self._cool - dt)
        if busy or self._cool > 0:
            return self.quality
        i = self.levels.get(self.scene, 0)
        self._over = self._over + dt if self.cost > 1.0 else max(0.0, self._over - 2 * dt)
        up = (self.LEVELS[i - 1] / self.LEVELS[i]) ** 2 if i else 1.0
        self._under = self._under + dt if self.cost * up < 0.8 else 0.0
        if self._over > (0.25 if self.cost > 1.6 else 0.8) and i < len(self.LEVELS) - 1:
            if self._clock - self._last_up.get(self.scene, -1e9) < 10:       # that climb was a mistake
                self._patience[self.scene] = min(240.0, self._patience.get(self.scene, 12.0) * 2.5)
            self.levels[self.scene] = i + (2 if self.cost > 1.9 and i < len(self.LEVELS) - 2 else 1)
            self._reset()
        elif i and self._under > self._patience.get(self.scene, 12.0):
            self.levels[self.scene] = i - 1
            self._last_up[self.scene] = self._clock
            self._reset()
        return self.quality

    def _reset(self):
        self._over = self._under = self.cost = 0.0
        self._cool = 0.7
