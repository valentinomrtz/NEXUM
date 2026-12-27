"""The set-up pages: projector, MIDI and settings."""
import os
import subprocess
import sys

import glfw
import numpy as np
from imgui_bundle import imgui

from .. import __version__
from ..output import SQUARE, convex, homography
from ..project import config_dir
from . import theme as T
from .kit import V2, Rect
from .theme import rgba

WALLS = (("wall_white", (1.0, 1.0, 1.0)), ("wall_cream", (1.0, .94, .82)), ("wall_grey", (.72, .73, .75)),
         ("wall_yellow", (1.0, .87, .55)), ("wall_blue", (.74, .86, 1.0)), ("wall_brick", (.86, .56, .44)))


class Page:
    def __init__(self, ui):
        self.ui, self.app, self.k = ui, ui.app, ui.k

    def card(self, c, h, title, number=None, note=None):
        """A titled panel cut from the top of `c`; returns its inner rect."""
        k, p = self.k, self.k.px
        extra = 0
        if note:
            extra = k.extent(note, T.SM, wrap=c.w - p(32))[1] + p(12)
        r = c.cut_top(p(h + 24 + 32) + extra, p(12))
        k.box(r, T.PANEL, 12)
        r = r.inset(p(16))
        head = r.cut_top(p(24), p(8))
        x = head.x
        if number:
            k.dl.add_circle_filled(V2(x + p(12), head.cy), p(12), rgba(T.RAISED), 24)
            k.text(x + p(12), head.cy, str(number), T.SM, T.ACCENT, True, 0.5)
            x += p(34)
        k.text(x, head.cy, title, T.LG if not number else T.MD, T.TEXT, True)
        if note:
            k.paragraph(r.x, r.y, r.w, note)
            r.cut_top(extra)
        return r

    def field(self, r, label, value=None, h=34):
        """One settings line: label left, room for a control right."""
        line = r.cut_top(self.k.px(h), self.k.px(6))
        self.k.text(line.x, line.cy, label, T.MD, T.DIM, max_w=line.w * .55)
        if value is not None:
            self.k.text(line.r, line.cy, value, T.MD, T.TEXT, True, 1.0)
        return line

    def toggle(self, r, key, label, on, fn, mark=None):
        line = self.field(r, label)
        if self.k.switch(key, line.r, line.cy, on).clicked:
            fn(not on)
        if mark:
            self.ui.mark(mark, line)

    def slide(self, r, key, label, value, lo, hi, text, default=None):
        k, p = self.k, self.k.px
        line = self.field(r, label, text)
        s = Rect(line.x + line.w * .42, line.y, line.w * .58 - p(64), line.h)
        return k.slider(key, s, value, lo, hi, default=default)[1]

    def columns_scroll(self, key, body, n, max_w=560):
        """Centred scrolling columns; returns (rect, columns)."""
        p = self.k.px
        c = self.k.begin_scroll(key, body)
        w = min(body.w - p(12), p(max_w) * n + p(12) * (n - 1))
        c = Rect(c.x + (body.w - w) / 2, c.y, w, c.h)
        return c.columns(n, p(12))


class ProjectorPage(Page):
    corner = -1

    def draw(self, body):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        right = body.cut_right(min(p(440), body.w * .38), p(12))
        self._canvas(body)
        out, o, pr = app.output, app.project["output"], app.project["projector"]
        c = k.begin_scroll("projscroll", right)

        n = len(out.monitors)
        r = self.card(c, 42 + n * 42, t("step_connect"), 1, None if n > 1 else t("step_connect_help"))
        home, target = out.home(), out.monitor if out.is_open else out.projector()
        for i, m in enumerate(out.monitors):
            line = r.cut_top(p(38), p(4))
            on = m == target
            h = k.hit(f"mon{i}", line)
            k.box(line, T.HOVER if h.hovered else T.RAISED, 8, border=T.ACCENT if on else None)
            k.icon(line.x + p(20), line.cy, "display", T.SM, T.ACCENT if on else T.DIM)
            size = f"{m[2][2]}×{m[2][3]}" + (f" · {m[3]} Hz" if m[3] else "")
            nm = m[0] + (f"  ({t('this_screen')})" if m == home else "")
            k.text(line.x + p(40), line.cy, nm, T.SM, T.TEXT, True, max_w=line.w - p(170))
            k.text(line.r - p(12), line.cy, size, T.SM, T.DIM, align=1.0)
            if h.clicked:
                o["monitor"] = m[0]
                app.project.touch()
                if out.is_open:
                    out.open(m, out.fullscreen)
        r.cut_top(p(4))
        b = r.cut_top(p(38))
        if k.button("popen", b, t("close_output" if out.is_open else "output_off"), "display", on=out.is_open, color=T.DANGER,
                    on_text="#ffffff", primary=False, size=T.MD).clicked:
            app.toggle_output()

        r = self.card(c, 48 + 3 * 40 - 6, t("step_shape"), 2, t("step_shape_help"))
        row = r.cut_top(p(38), p(10)).columns(2, p(8))
        if k.button("grid", row[0], t("test_grid"), "crosshair", on=out.pattern).clicked:
            app.set_pattern(not out.pattern)
        k.tip(None, "O")
        if k.button("cornersreset", row[1], t("corners_reset"), "undo").clicked:
            o["corners"] = [list(x) for x in SQUARE]
            app.project.touch()
        for key in ("flip_x", "flip_y"):
            self.toggle(r, key, t(key), o[key], lambda v, key=key: (o.__setitem__(key, v), app.project.touch()))
        v = self.slide(r, "feather", t("feather"), o["feather"], 0.0, 0.2, f"{o['feather'] * 500:.0f}", 0.0)
        if v is not None:
            o["feather"] = v
            app.project.touch()

        r = self.card(c, 2 * 44 + 40, t("step_wall"), 3, t("step_wall_help"))
        cells = [w for _ in range(2) for w in r.cut_top(p(38), p(6)).columns(3, p(6))]
        for (key, rgb), cell in zip(WALLS, cells):
            on = all(abs(a - b) < .01 for a, b in zip(pr["wall"], rgb))
            h = k.hit(key, cell)
            k.box(cell, T.HOVER if h.hovered else T.RAISED, 8, border=T.ACCENT if on else None)
            col = "#" + "".join(f"{int(v * 255):02x}" for v in rgb)
            k.dl.add_circle_filled(V2(cell.x + p(19), cell.cy), p(8), rgba(col), 24)
            k.text(cell.x + p(34), cell.cy, t(key), T.SM, T.TEXT if on else T.DIM, True, max_w=cell.w - p(40))
            if h.clicked:
                pr["wall"] = list(rgb)
                app.project.touch()
        line = self.field(r, t("wall_custom"))
        imgui.set_cursor_screen_pos(V2(line.r - p(120), line.cy - p(13)))
        imgui.set_next_item_width(p(120))
        imgui.push_style_var(imgui.StyleVar_.frame_padding, V2(0, p(6)))
        f = imgui.ColorEditFlags_
        ch, col = imgui.color_edit3("##wall", list(pr["wall"]), f.no_inputs | f.no_label | f.no_options)
        imgui.pop_style_var()
        if ch:
            pr["wall"] = [float(min(1, max(.2, v))) for v in list(col)[:3]]
            app.project.touch()

        on = bool(pr["enabled"])
        r = self.card(c, 40 + 4 * 40 - 6, t("step_light"), 4, t("projector_mode_help"))
        self.toggle(r, "projmode", t("projector_mode"), on, app.set_projector, "projector")
        for key, label, lo, hi, d in (("amount", "amount", 0, 1, 1.0), ("gamma", "gamma", 1.0, 2.0, 1.25),
                                      ("saturation", "saturation", 1.0, 1.8, 1.3), ("crush", "crush", 0.0, 0.12, .02)):
            v = self.slide(r, "p" + key, t(label), pr[key], lo, hi, f"{(pr[key] - lo) / (hi - lo) * 100:.0f}", d)
            if v is not None:
                pr[key] = v
                pr["enabled"] = True
                app.project.touch()
        k.end_scroll(c.y - p(12))

    def _canvas(self, r):
        k, app, p = self.k, self.app, self.k.px
        k.box(r, T.PANEL, 12)
        out, o = app.output, app.project["output"]
        m = out.monitor or out.projector()
        aspect = m[2][2] / m[2][3] if m else 16 / 9
        a = r.inset(p(36))
        w = min(a.w, a.h * aspect)
        a = Rect(a.cx - w / 2, a.cy - w / aspect / 2, w, w / aspect)
        k.box(a, "#050607", 0)

        def pos(c):
            return V2(a.x + c[0] * a.w, a.b - c[1] * a.h)
        inv = homography(o["corners"])
        if inv is not None:
            fwd, n = np.linalg.inv(inv), 10
            q = np.array([[(i / n, j / n, 1.0) for j in range(n + 1)] for i in range(n + 1)]) @ fwd.T
            q = q[..., :2] / q[..., 2:]
            img, white = k.image(app.engine.output.tex), rgba("#ffffff", 0.35 if out.pattern else 1.0)
            fx, fy = o["flip_x"], o["flip_y"]

            def uv(i, j):
                return V2(1 - i / n if fx else i / n, 1 - j / n if fy else j / n)
            for i in range(n):
                for j in range(n):
                    k.dl.add_image_quad(img, pos(q[i, j]), pos(q[i + 1, j]), pos(q[i + 1, j + 1]), pos(q[i, j + 1]),
                                        uv(i, j), uv(i + 1, j), uv(i + 1, j + 1), uv(i, j + 1), white)
            if out.pattern:
                for i in range(n + 1):
                    for line in (q[i], q[:, i]):
                        k.dl.add_polyline([pos(c) for c in line], rgba(T.TEXT, .5), p(1), 0)
        cs = [pos(c) for c in o["corners"]]
        for i in range(4):
            k.dl.add_line(cs[i], cs[(i + 1) % 4], rgba(T.TEXT, .6), p(1.5))
        k.dl.add_rect(V2(a.x, a.y), V2(a.r, a.b), rgba("#3a404b"))
        if m:
            k.text(a.x, a.y - p(14), f"{m[0]}  ·  {m[2][2]}×{m[2][3]}", T.SM, T.MUTED)
        any_active = False
        for i, c in enumerate(cs):
            s = p(44)
            h = k.hit(f"corner{i}", Rect(c.x - s / 2, c.y - s / 2, s, s))
            if h.pressed:
                self.corner = i
            if h.held:
                d = imgui.get_io().mouse_delta
                fine = 0.2 if imgui.get_io().key_shift else 1.0
                self._move(i, d.x / a.w * fine, -d.y / a.h * fine)
                any_active = True
            sel = self.corner == i
            grow = k.anim(f"corner{i}", float(h.hovered or h.held))
            k.dl.add_circle_filled(c, p(10 + 3 * grow), rgba(T.ACCENT if sel else T.TEXT), 32)
            k.dl.add_circle_filled(c, p(5), rgba(T.BG), 24)
        if imgui.is_mouse_clicked(0) and not any_active:
            m_ = imgui.get_io().mouse_pos
            if r.contains(m_) and all(abs(m_.x - c.x) + abs(m_.y - c.y) > p(40) for c in cs):
                self.corner = -1
        out.corner = self.corner

    def _move(self, i, dx, dy):
        o = self.app.project["output"]
        cs = [list(c) for c in o["corners"]]
        cs[i] = [min(1.0, max(0.0, cs[i][0] + dx)), min(1.0, max(0.0, cs[i][1] + dy))]
        if convex(cs):
            o["corners"] = cs
            self.app.project.touch()

    def key(self, key, mods):
        """Arrow keys nudge the chosen corner by one output pixel (Shift: ten)."""
        d = {glfw.KEY_LEFT: (-1, 0), glfw.KEY_RIGHT: (1, 0), glfw.KEY_UP: (0, 1), glfw.KEY_DOWN: (0, -1)}.get(key)
        if d is None or self.corner < 0:
            return False
        m = self.app.output.monitor or self.app.output.projector()
        w, h = m[2][2:] if m else (1920, 1080)
        s = 10 if mods & glfw.MOD_SHIFT else 1
        self._move(self.corner, d[0] * s / w, d[1] * s / h)
        return True


class MidiPage(Page):
    def draw(self, body):
        from ..midi import device_name, label
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        midi = app.midi
        a, b = self.columns_scroll("midi", body, 2)
        ports = [(x, True) for x in list(midi.devices)] + [(x, False) for x in sorted(midi.busy)]
        r = self.card(a, max(1, len(ports)) * 44, t("midi_devices"))
        if not ports:
            k.text(r.x, r.y + p(18), t("midi_missing" if midi.error == "rtmidi" else "midi_none"), T.MD, T.DIM, max_w=r.w)
        for port, ok in ports:
            line = r.cut_top(p(38), p(6))
            k.box(line, T.RAISED, 8)
            k.dl.add_circle_filled(V2(line.x + p(18), line.cy), p(4), rgba(T.ACCENT if ok else T.WARN))
            k.text(line.x + p(34), line.cy, device_name(port), T.MD, T.TEXT, True, max_w=line.w - p(200))
            k.text(line.r - p(12), line.cy, t("midi_ready" if ok else "midi_busy"), T.SM, T.DIM if ok else T.WARN, align=1.0)
        r = self.card(a, 0, "DJ", note=t("midi_note"))
        r = self.card(a, 34, t("takeover"), note=t("takeover_help"))
        self.toggle(r, "takeover", t("takeover"), midi.settings["takeover"],
                    lambda v: (midi.settings.__setitem__("takeover", v), app.project.touch()))

        rows = [(d, key, cid) for d, m in midi.settings["maps"].items() for key, cid in m.items()]
        r = self.card(b, max(1, len(rows)) * 40, t("midi_maps"), note=None if rows else t("midi_empty"))
        for d, key, cid in rows:
            line = r.cut_top(p(36), p(4))
            k.box(line, T.RAISED, 8)
            k.text(line.x + p(12), line.cy, self.ui.label_of(cid), T.MD, T.TEXT, True, max_w=line.w * .45)
            k.text(line.r - p(44), line.cy, f"{label(key)}  ·  {d}", T.SM, T.DIM, align=1.0, max_w=line.w * .42)
            if k.button(f"del{d}{key}", Rect(line.r - p(34), line.y + p(4), p(28), p(28)), icon="close", quiet=True).clicked:
                midi.settings["maps"][d].pop(key, None)
                app.project.touch()
        k.end_scroll(max(a.y, b.y) - p(12))


class SettingsPage(Page):
    def draw(self, body):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        o, proj = app.project["output"], app.project
        a, b = self.columns_scroll("settings", body, 2)

        def put(table, key):
            def fn(v):
                table[key] = v
                app.apply_output_settings()
            return fn
        gpu = app.gpu_name.lower()
        slow = any(x in gpu for x in ("intel", "llvmpipe", "microsoft", "gdi", "softpipe"))
        r = self.card(a, 3 * 64 + 40 + 52, t("performance"))
        for key, label, opts in (
                ("res", "resolution", [("720", "720p"), ("900", "900p"), ("1080", "1080p"), ("1440", "1440p"), ("output", t("match_output"))]),
                ("fps", "frame_rate", [(30, "30"), (60, "60"), (120, "120")]),
                ("quality", "max_quality", [(0.5, "50 %"), (0.72, "72 %"), (0.85, "85 %"), (1.0, "100 %")])):
            k.text(r.x, r.y + p(6), t(label), T.SM, T.DIM)
            r.cut_top(p(18))
            v = k.segmented("set" + key, r.cut_top(p(34), p(12)), opts, o[key])
            if v is not None:
                put(o, key)(v)
        self.toggle(r, "autoq", t("auto_quality"), o["auto_quality"], put(o, "auto_quality"))
        r.cut_top(k.paragraph(r.x, r.y, r.w, t("auto_quality_help"), T.SM, T.MUTED), p(12))
        w, h = app.engine.size
        k.text(r.x, r.y + p(8), f"{w}×{h}  ·  {app.fps:.0f} fps  ·  GPU {app.gpu_ms:.1f} ms  ·  {t('interface')} {app.ui_ms:.1f} ms",
               T.SM, T.DIM)

        r = self.card(a, 26, t("gpu"), note=t("gpu_slow") if slow else None)
        k.text(r.x, r.y + p(10), app.gpu_name, T.SM, T.TEXT, True, max_w=r.w)

        r = self.card(b, 2 * 60 + 40, t("interface"))
        for key, label, opts in (("lang", "language", [("es", "Español"), ("en", "English")]),
                                 ("ui_scale", "ui_size", [(0.85, "85 %"), (1.0, "100 %"), (1.15, "115 %"), (1.3, "130 %")])):
            k.text(r.x, r.y + p(6), t(label), T.SM, T.DIM)
            r.cut_top(p(18))
            v = k.segmented("set" + key, r.cut_top(p(34), p(12)), opts, proj[key])
            if v is not None:
                proj[key] = v
        self.toggle(r, "autoopen", t("auto_open"), o["auto_open"], put(o, "auto_open"))

        r = self.card(b, 3 * 40 - 6, t("autopilot"))
        for key, label in (("palettes", "auto_palettes"), ("presets", "use_presets"), ("flash", "drop_flash")):
            self.toggle(r, "ap_" + key, t(label), proj["autopilot"][key], lambda v, key=key: app.set_pilot_option(key, v))

        r = self.card(b, 40 + 26, t("config_folder"))
        line = r.cut_top(p(38), p(8))
        if k.button("openfolder", line.cut_left(p(160)), t("open_folder"), "link").clicked:
            open_folder(config_dir())
        k.text(r.x, r.y + p(8), f"{config_dir()}   ·   {t('version')} {__version__}", T.XS, T.MUTED, max_w=r.w)
        k.end_scroll(max(a.y, b.y) - p(12))


def open_folder(path):
    if sys.platform == "win32":
        os.startfile(path)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
