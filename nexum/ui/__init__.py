"""The control window."""
import logging
import time

import glfw
import moderngl
import numpy as np
from imgui_bundle import imgui

from . import theme as T
from .backend import ImguiBackend
from .controls import KNOB
from .kit import V2, Kit, Rect
from .live import LivePage
from .pages import MidiPage, ProjectorPage, SettingsPage
from .shell import Shell
from .shortcuts import FX_KEYS, handle
from .strings import Tr
from .theme import rgba

log = logging.getLogger("vj.ui")


class ControlUI:
    def __init__(self, app):
        self.app = app
        self.tr = Tr(app.project)
        self.t, self.n = self.tr.t, self.tr.name
        self.backend = ImguiBackend(app.ctx, app.window)
        self.k = Kit(self.backend.image)
        self.thumbs = self._load_thumbs()
        self.brand = self._load_brand()
        self.page, self.help = "live", False
        self.ctx_target = None                 # what the right-click menu is about
        self._open, self._popup_pos = None, (0, 0)
        self._fails, self._last_input = 0, 0.0
        self.text_input = self.close_popup = False
        self.fx_keys = dict(zip((d.key for d in app.fx_defs if d.momentary), (n for _k, n in FX_KEYS)))
        self.shell = Shell(self)
        self.pages = {"live": LivePage(self), "projector": ProjectorPage(self), "midi": MidiPage(self),
                      "settings": SettingsPage(self)}

    def _load_brand(self):
        """The NEXUM mark and logo as white textures with their artwork in alpha."""
        from .. import brand
        out = {}
        for key in ("mark", "logo"):
            a = brand.assets().get(key)
            if a is None:
                continue
            rgba = np.full((*a.shape, 4), 255, np.uint8)
            rgba[..., 3] = a
            tex = self.app.ctx.texture((a.shape[1], a.shape[0]), 4, rgba.tobytes(), alignment=1)
            tex.build_mipmaps()
            tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
            out[key] = tex
        return out

    def _load_thumbs(self):
        out = {}
        try:
            from PIL import Image
        except ImportError:
            log.warning("Pillow missing: no thumbnails")
            return out
        for path in T.THUMBS.glob("*.jpg"):
            try:
                im = Image.open(path).convert("RGB")
                tex = self.app.ctx.texture(im.size, 3, im.tobytes(), alignment=1)
                tex.build_mipmaps()
                out[path.stem] = tex
            except Exception:
                log.exception("thumbnail %s", path)
        return out

    @property
    def active(self):
        """Someone is using the control window right now."""
        return time.monotonic() - self._last_input < 0.6

    def scale(self):
        try:
            s = glfw.get_window_content_scale(self.app.window)[0]
        except Exception:
            s = 1.0
        w, h = glfw.get_framebuffer_size(self.app.window)
        s *= self.app.project["ui_scale"]
        return max(0.7, min(s, w / 1240, h / 700))

    # -- frame -------------------------------------------------------------------------
    def _run(self, draw):
        w, h = glfw.get_framebuffer_size(self.app.window)
        if w < 1 or h < 1:
            return
        self.backend.begin()
        try:
            self.k.frame(self.scale())
            imgui.set_next_window_pos(V2(0, 0))
            imgui.set_next_window_size(V2(w, h))
            f = imgui.WindowFlags_
            imgui.begin("root", None, f.no_decoration | f.no_move | f.no_saved_settings | f.no_bring_to_front_on_focus
                        | f.no_nav | f.no_scroll_with_mouse)
            draw(Rect(0, 0, w, h))
            imgui.end()
            self.backend.end([int(T.BG[i:i + 2], 16) / 255 for i in (1, 3, 5)])
            self._fails = 0
        except Exception:
            self._fails += 1
            self.backend.abort()
            if self._fails in (1, 2, 20):
                log.exception("UI frame failed")
            if self._fails > 3:                   # go back to a page that works
                self.page, self.help, self.ctx_target = "live", False, None
            return
        glfw.swap_buffers(self.app.window)

    def frame(self):
        io = imgui.get_io()
        d = io.mouse_delta
        if d.x or d.y or io.mouse_wheel or any(io.mouse_down[i] for i in range(3)):
            self._last_input = time.monotonic()
        self._run(self._draw)
        self.text_input = io.want_text_input

    def _draw(self, r):
        p = self.k.px
        self.shell.top(r.cut_top(p(56)))
        self.shell.transport(r.cut_bottom(p(104)))
        r = r.inset(p(12), 0)
        r.cut_bottom(0, p(12))
        self.shell.banner(r)
        self.pages[self.page].draw(r)
        self.shell.toasts(r)
        self._popups()
        if self.help:
            self.shell.shortcut_sheet()

    def splash(self, progress, label):
        self._run(lambda r: self.shell.splash(r, progress, label))

    def key(self, window, key, action, mods):
        self._last_input = time.monotonic()
        if window == self.app.window:
            self.backend.on_key(key, action != glfw.RELEASE, mods)
        handle(self, key, action, mods)

    def close(self):
        if self.shell.meters:
            self.shell.meters.close()
        self.backend.close()

    # -- popups (opened from the root window so ids always match) ------------------------
    def popup(self, name, x=None, y=None):
        self._open, self._popup_pos = name, (x, y)

    def context(self, control_id=None, **extra):
        m = imgui.get_io().mouse_pos
        self.ctx_target = dict(id=control_id, **extra)
        self.popup("context", m.x, m.y)

    def mark(self, control_id, r, menu=True):
        """Call after drawing a control: right-click menu and MIDI-learn glow."""
        k, midi = self.k, self.app.midi
        if menu and imgui.is_mouse_clicked(1) and imgui.is_window_hovered() and r.contains(imgui.get_io().mouse_pos):
            self.context(control_id)
        if midi.learning == control_id:
            a = 0.55 + 0.45 * abs((time.monotonic() * 1.6) % 2 - 1)
            k.box(r, T.WARN, 7, alpha=0.14 * a, border=T.WARN, border_w=2, border_alpha=a)

    def _popups(self):
        if self._open:
            imgui.open_popup(self._open)
            self._open = None
        x, y = self._popup_pos
        for name, w, fill in (("context", 250, self._context_menu), ("transitions", 220, self._transition_menu),
                              ("looks", 260, self._looks_menu), ("sources", 520, self.shell.source_menu),
                              ("bpm", 260, self.shell.bpm_menu)):
            c = self.k.begin_popup(name, w, x, y, above=name in ("sources", "bpm"))
            if c is not None:
                try:
                    fill(c)
                    if self.close_popup:
                        imgui.close_current_popup()
                finally:
                    self.k.end_popup(c)
        self.close_popup = False
        self.shell.after_popups()

    def _title(self, c, text):
        line = c.cut_top(self.k.px(26), self.k.px(2))
        self.k.text(line.x + self.k.px(12), line.cy, text, T.XS, T.MUTED, True, max_w=line.w - self.k.px(20))

    def label_of(self, cid):
        """Readable name of a control for menus and the MIDI page."""
        c = self.app.controls.get(cid)
        if c is None:
            return cid
        if cid.startswith("scene."):
            return f"{self.t('knobs')} {c.label}"
        head = cid.split(".")[0]
        return self.n(self.t(c.label)) if head not in ("genre", "palette") or cid in ("palette.next", "palette.prev") else \
            f"{self.t('style' if head == 'genre' else 'palette')}: {c.label}"

    def _context_menu(self, c):
        app, k, tgt = self.app, self.k, self.ctx_target
        if not tgt:
            return imgui.close_current_popup()
        cid, close = tgt["id"], False
        ctl = app.controls.get(cid)
        i = tgt.get("look")
        self._title(c, app.project["looks"][i]["name"] if i is not None and i < len(app.project["looks"]) else self.label_of(cid))
        if "clip" in tgt:
            name = tgt["clip"]
            out = name in app.pilot.exclude
            if k.row("cnext", c, self.t("set_next"), "next").clicked:
                app.pilot.queue(name)
                close = True
            if k.row("cex", c, self.t("include" if out else "exclude"), "eye" if out else "eye_off").clicked:
                app.set_exclude(name, not out)
                close = True
        if i is not None:
            if k.row("cov", c, self.t("overwrite"), "save").clicked:
                app.save_look(app.project["looks"][i]["name"], i)
                close = True
            if k.row("cdel", c, self.t("delete"), "trash", color=T.DANGER).clicked:
                app.delete_look(i)
                close = True
        if ctl is not None:
            if ctl.kind == KNOB and ctl.default is not None and k.row("cdef", c, self.t("default_value"), "undo").clicked:
                ctl.set(app.genre.look.get(cid.removeprefix("look."), ctl.default))
                close = True
            if app.midi.error != "rtmidi":
                bound = app.midi.bindings(cid)
                if k.row("clearn", c, self.t("midi_learn"), "midi").clicked:
                    app.midi.learning = cid
                    close = True
                if bound:
                    from ..midi import label
                    if k.row("cforget", c, self.t("midi_forget"), "close", note=label(bound[0][1])).clicked:
                        app.midi.unbind(cid)
                        close = True
        if close:
            imgui.close_current_popup()

    def _transition_menu(self, c):
        tr = self.app.project["transition"]
        for name in ("", *self.app.engine.transitions.NAMES):
            if self.k.row("tr" + name, c, self.n(name) if name else self.t("auto"), on=tr["name"] == name, height=30).clicked:
                tr["name"] = name
                self.app.project.touch()
                imgui.close_current_popup()

    def _looks_menu(self, c):
        looks = self.app.project["looks"]
        if not looks:
            c.cut_top(self.k.paragraph(c.x + self.k.px(10), c.y + self.k.px(8), c.w - self.k.px(20), self.t("no_looks"))
                      + self.k.px(18))
        for i, x in enumerate(looks):
            h = self.k.row(f"lk{i}", c, x["name"], "star", on=self.app.look_index == i)
            if h.clicked:
                self.app.recall_look(i)
                imgui.close_current_popup()
            if h.right:
                imgui.close_current_popup()
                self.context(f"user.{i + 1}", look=i)
