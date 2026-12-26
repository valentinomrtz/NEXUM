"""The render engine: scenes -> transition -> FX -> post -> output texture."""
import logging
import time as _time

import moderngl
import numpy as np

from ..audio.frame import HISTORY, N_BANDS, N_WAVE, AudioFrame
from . import palette as pal
from .fx import FxRack
from .gfx import UNIT_AUDIO, UNIT_ENV, UNIT_HISTORY, Gfx
from .post import Post, PostSettings
from .transitions import Transitions

log = logging.getLogger("vj.engine")
_ENV_STYLES = {"studio": 0, "neon": 1, "horizon": 2, "void": 3}


class _Layer:
    """HDR colour + depth a scene renders into (MSAA + resolve if asked)."""

    def __init__(self, gfx, size, msaa):
        self.size, self.msaa = size, msaa
        self.resolved = gfx.target(size, depth=True)
        self.ms = gfx.target(size, depth=True, samples=gfx.max_samples) if msaa and gfx.max_samples > 1 else None

    @property
    def draw(self):
        return self.ms or self.resolved

    def release(self):
        self.resolved.release()
        if self.ms:
            self.ms.release()


class Engine:
    def __init__(self, ctx, size=(1920, 1080), scenes=None):
        from ..scenes import load_all
        self.ctx, self.gfx = ctx, Gfx(ctx)
        self.size = tuple(size)
        self.classes = scenes if scenes is not None else load_all()
        self.instances, self.broken = {}, {}
        self.current = self.previous = None       # Scene instances
        self.transition, self.t_pos, self.t_len = "Crossfade", 1.0, 1.0

        self.settings = PostSettings()
        self.speed, self.intensity = 1.0, 1.0
        self.quality = 1.0                         # global render scale
        self.palette_name = pal.DEFAULT
        self.palette = pal.linear(self.palette_name)
        self._pal_target = self.palette.copy()

        self.flow, self.frame_index = 0.0, 0
        self._prev_vp = {}
        g = self.gfx
        self._globals = ctx.buffer(reserve=16 * 13 + 64 * 5, dynamic=True)
        self._env_tex = ctx.texture((512, 256), 4, dtype="f2")
        self._env_tex.repeat_x, self._env_tex.repeat_y = True, False
        self._env_fbo = ctx.framebuffer([self._env_tex])
        self._env_pass = g.fullscreen("post/env.frag")
        self._copy = g.fullscreen("post/copy.frag")
        self._audio_tex = ctx.texture((512, 2), 1, dtype="f4")
        self._audio_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self._audio_tex.repeat_x = self._audio_tex.repeat_y = False
        self._hist = np.zeros((HISTORY, N_BANDS), "f4")
        self._hist_acc = 0.0
        self._hist_tex = ctx.texture((N_BANDS, HISTORY), 1, dtype="f4")
        self._hist_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self._hist_tex.repeat_x = self._hist_tex.repeat_y = False
        self.transitions = Transitions(g)
        self._layers = {}
        self._build_targets()
        self.fx = FxRack(g, self.size)
        self.post = Post(g, self.size)

    # -- sizes -------------------------------------------------------------
    def _build_targets(self):
        self.mix = self.gfx.target(self.size)
        self.up = [self.gfx.target(self.size), self.gfx.target(self.size)]
        self.output = self.gfx.target(self.size, dtype="f1")

    def resize(self, size):
        size = (max(16, int(size[0])), max(16, int(size[1])))
        if size == self.size:
            return
        self.size = size
        for t in (self.mix, *self.up, self.output):
            t.release()
        self._build_targets()
        self.fx.resize(size)
        self.post.resize(size)

    def _scene_size(self, s):
        k = s.render_scale * self.quality
        return max(16, int(self.size[0] * k)), max(16, int(self.size[1] * k))

    # -- scenes --------------------------------------------------------------
    def load(self, name):
        """Instantiate (compile) a scene. Returns it, or None if it fails."""
        if name in self.instances:
            return self.instances[name]
        if name in self.broken:
            return None
        try:
            t = _time.perf_counter()
            cls = self.classes[name]
            k = cls.render_scale * self.quality
            self.instances[name] = cls(self.gfx, (max(16, int(self.size[0] * k)), max(16, int(self.size[1] * k))))
            log.info("loaded %s in %.0f ms", name, (_time.perf_counter() - t) * 1e3)
            return self.instances[name]
        except Exception as exc:
            log.exception("scene %s failed to load", name)
            self.broken[name] = str(exc)
            return None

    def go(self, name, transition=None, seconds=1.0, palette=None):
        """Launch a scene. With seconds <= 0 it is a hard cut."""
        s = self.load(name)
        if palette:
            self.set_palette(palette)
        if s is None or s is self.current:
            return s is not None
        self.previous, self.current = self.current, s
        self.transition = transition or self.transition
        self.t_len = seconds
        self.t_pos = 0.0 if self.previous is not None and seconds > 0 else 1.0
        s.triggered()
        return True

    def set_palette(self, name, instant=False):
        self.palette_name = name
        self._pal_target = pal.linear(name)
        if instant:
            self.palette = self._pal_target.copy()

    @property
    def transitioning(self):
        return self.t_pos < 1.0 and self.previous is not None

    # -- per frame -------------------------------------------------------------
    def _upload_audio(self, a):
        row = np.empty((2, 512), "f4")
        x = np.linspace(0, N_BANDS - 1, 512)
        row[0] = np.interp(x, np.arange(N_BANDS), a.spectrum)
        row[1] = np.interp(np.linspace(0, N_WAVE - 1, 512), np.arange(N_WAVE), a.waveform) * 0.5 + 0.5
        self._audio_tex.write(row.tobytes())
        self._hist_acc += a.dt * HISTORY / 4.0
        n = min(HISTORY, int(self._hist_acc))
        if n:
            self._hist_acc -= n
            self._hist = np.roll(self._hist, n, axis=0)
            self._hist[:n] = a.spectrum
        else:
            self._hist[0] = np.maximum(self._hist[0], a.spectrum)
        self._hist_tex.write(self._hist.tobytes())

    def _write_globals(self, s, a, size):
        cam, (w, h) = s.cam, size
        v, p = cam.view(), cam.proj(w / h)
        vp = p @ v
        prev = self._prev_vp.get(s.name, vp)
        self._prev_vp[s.name] = vp
        vec = np.zeros((13, 4), "f4")
        vec[0] = (w, h, 1 / w, 1 / h)
        vec[1] = (a.time, a.dt, self.flow, self.frame_index)
        k = self.intensity
        vec[2] = np.minimum(1.3, np.array([a.bass, a.lowmid, a.mid, a.high]) * k)
        vec[3] = np.minimum(1.5, np.array([a.kick, a.snare, a.hat, a.drop]) * k)
        vec[4] = (a.beat_phase, a.bar_phase, a.beat_count % 4096, a.bpm)
        vec[5] = (a.level, a.energy, a.buildup, a.phrase_phase)
        vec[6:11] = self.palette
        vec[11, :3] = cam.pos
        vec[12] = (k, s.env_intensity, cam.near, cam.far)
        mats = np.stack([v, p, vp, np.linalg.inv(vp), prev]).transpose(0, 2, 1).astype("f4")
        self._globals.write(vec.tobytes() + mats.tobytes())
        self._globals.bind_to_uniform_block(0)

    def _render_scene(self, s, a, slot):
        size = self._scene_size(s)
        if s.size != size:
            s.size = size
            s.resize(size)
        key = (slot, bool(s.msaa))
        layer = self._layers.get(key)
        if layer is None or layer.size != size:
            if layer:
                layer.release()
            layer = self._layers[key] = _Layer(self.gfx, size, s.msaa)
        s.tick(a, self.flow)
        self._write_globals(s, a, size)
        self._env_pass.run(self._env_fbo, u_style=_ENV_STYLES[s.env], u_spin=self.flow * 0.05)
        self._env_tex.build_mipmaps()
        self._env_tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        self._env_tex.use(UNIT_ENV)
        self._hist_tex.use(UNIT_HISTORY)
        self._audio_tex.use(UNIT_AUDIO)
        t = layer.draw
        t.use()
        t.fbo.depth_mask = True
        t.clear(0, 0, 0, 1)
        self.gfx.state(depth=True)
        s.render(t)
        t.fbo.depth_mask = True
        if layer.ms:
            self.ctx.copy_framebuffer(layer.resolved.fbo, layer.ms.fbo)
        img = layer.resolved
        if s.dof and size == self.size:
            img = self.post.dof(img, layer.resolved.depth, s.focus, s.dof.get("aperture", 0.6))
        if img.size != self.size or slot == 1 or img is not layer.resolved:
            self._copy.tex(u_src=img).run(self.up[slot])
            img = self.up[slot]
        return img

    def render(self, a: AudioFrame):
        """Render one frame; the result is self.output.tex (display-ready)."""
        self.frame_index += 1
        self.flow += a.dt * self.speed * (0.30 + 0.75 * a.energy + 0.45 * a.bass + 0.5 * a.kick)
        self.palette += (self._pal_target - self.palette) * (1 - np.exp(-2.5 * a.dt))
        self._upload_audio(a)
        if self.current is None:
            self.output.clear()
            return self.output
        try:
            img, look = self._compose(a)
        except Exception as exc:                   # a live show must never stop
            bad = self._active.name
            log.exception("scene %s crashed", bad)
            self.broken[bad] = str(exc)
            self.instances.pop(bad, None)
            alive = [n for n in self.instances if n not in self.broken]
            self.previous, self.t_pos = None, 1.0
            self.current = self.instances[alive[0]] if alive else None
            return self.output
        img = self.fx.apply(img, a)
        self.post.finish(img, look, self.settings, self.output)
        self.gfx.collect()
        return self.output

    def _compose(self, a):
        self._active = self.current
        look = dict(self.current.look)
        if not self.transitioning:
            self.previous = None
            return self._render_scene(self.current, a, 0), look
        self.t_pos = min(1.0, self.t_pos + a.dt / max(1e-3, self.t_len))
        self._active = self.previous
        img_a = self._render_scene(self.previous, a, 0)
        self._active = self.current
        img_b = self._render_scene(self.current, a, 1)
        self.transitions.render(self.transition, img_a, img_b, self.t_pos, self.mix, a)
        from .post import LOOK_DEFAULTS
        la, lb = {**LOOK_DEFAULTS, **self.previous.look}, {**LOOK_DEFAULTS, **self.current.look}
        look = {k: la[k] + (lb[k] - la[k]) * self.t_pos for k in lb}
        return self.mix, look
