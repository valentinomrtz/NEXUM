"""The frame around every page: top bar, transport, splash, toasts, help."""
import math
import time

import numpy as np
from imgui_bundle import imgui

from . import theme as T
from .controls import TONES
from .kit import V2, Rect
from .shortcuts import SHEET
from .theme import rgba

NAV = (("live", "grid"), ("projector", "display"), ("midi", "midi"), ("settings", "gear"))


class Shell:
    def __init__(self, ui):
        self.ui, self.app, self.k = ui, ui.app, ui.k
        self._levels = np.zeros(48)
        self._no_signal, self._confirm = False, 0.0
        self._smooth, self._inputs = {}, False
        self.meters, self._meters_used, self._offered = None, False, False

    # -- top bar --------------------------------------------------------------------------
    def art(self, key, x, y, h, color="#ffffff", align=0.0):
        """Brand artwork `h` px tall, vertically centred on y. Returns its width (0 if missing)."""
        tex = self.ui.brand.get(key)
        if tex is None:
            return 0
        w = h * tex.size[0] / tex.size[1]
        x -= w * align
        self.k.dl.add_image(self.k.image(tex), V2(round(x), round(y - h / 2)), V2(round(x + w), round(y + h / 2)),
                            V2(0, 0), V2(1, 1), rgba(color))
        return w

    def logo(self, x, y, s):
        """The NEXUM mark; three bars if the artwork is missing."""
        w = self.art("mark", x, y, s * 1.3)
        if w:
            return w
        for i, h in enumerate((0.45, 1.0, 0.7)):
            w = s * 0.2
            px = x + i * w * 1.6
            self.k.dl.add_rect_filled(V2(px, y - s * h / 2), V2(px + w, y + s * h / 2), rgba(T.ACCENT), w / 2)
        return s * 0.84

    def top(self, r):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        r = r.inset(p(16), p(10))
        w = self.logo(r.x, r.cy, p(20))
        k.text(r.x + w + p(10), r.cy, "NEXUM", T.LG, T.TEXT, True)
        x = r.x + w + p(10) + k.measure("NEXUM", T.LG, True) + p(28)
        for key, icon in NAV:
            on = self.ui.page == key
            bw = k.measure(t(key), T.MD, True) + p(50)
            b = Rect(x, r.y, bw, r.h)
            h = k.hit("nav" + key, b)
            hov, act = k.anim("navh" + key, float(h.hovered)), k.anim("nav" + key, float(on))
            if hov > .01 or act > .01:
                k.box(b, T.mix(T.BG, T.HOVER, max(hov * .6, act * .9)), 8)
            fg = T.mix(T.DIM, T.TEXT, max(act, hov))
            k.icon(b.x + p(20), b.cy, icon, T.SM, T.mix(fg, T.ACCENT, act))
            k.text(b.x + p(36), b.cy, t(key), T.MD, fg, True)
            if h.clicked:
                self.ui.page = key
            x += bw + p(4)
        # right side: help, performance, projector
        b = r.cut_right(r.h, p(8))
        if k.button("help", b, icon="help", quiet=True).clicked:
            self.ui.help = True
        k.tip(t("help"), "F12")
        out = app.output
        asking = out.is_open and time.monotonic() < self._confirm         # one stray click must not end the show
        label = t("close_ask" if asking else "output_on") if out.is_open else t("output_off")
        bw = k.measure(label, T.SM, True) + p(48)
        b = r.cut_right(bw, p(16))
        if k.button("output", b, label, "display", on=out.is_open, color=T.DANGER, on_text="#ffffff").clicked:
            if out.is_open and not asking:
                self._confirm = time.monotonic() + 2.5
            else:
                app.toggle_output()
        k.tip(out.monitor[0] if out.is_open else t("step_connect_help"), "F")
        self.ui.mark("output", b)
        slow = app.fps < app.project["output"]["fps"] * .95
        q = app.engine.quality
        stat = f"{app.fps:.0f} fps  ·  {app.gpu_ms:.1f} ms" + (f"  ·  {q * 100:.0f} %" if q < 0.995 else "")
        b = Rect(r.r - k.measure(stat, T.SM), r.y, k.measure(stat, T.SM), r.h)
        h = k.hit("perf", b)
        k.text(r.r, r.cy, stat, T.SM, T.WARN if slow else T.TEXT if h.hovered else T.DIM, align=1.0)
        if h.clicked:
            self.ui.page = "settings"
        k.tip(t("tip_perf", gpu=app.gpu_name, w=app.engine.size[0], h=app.engine.size[1], ms=f"{app.gpu_ms:.1f}",
                q=f"{q * 100:.0f}"))
        r.cut_right(k.measure(stat, T.SM), p(16))
        last = app.midi.last
        if app.midi.devices:
            lit = last and time.monotonic() - last[2] < 0.15
            k.text(r.r, r.cy, "MIDI", T.SM, T.ACCENT if lit else T.MUTED, True, 1.0)

    def banner(self, r):
        """Loud, but only after the silence is clearly not just a gap in the mix."""
        app, k, p, t = self.app, self.k, self.k.px, self.ui.t
        self._no_signal = not app.audio.is_demo and app.audio.silent_for > (6 if not self._no_signal else 0)
        if not (app.audio.heard or app.audio.is_demo or self._offered) and app.audio.silent_for > 5:
            self._offered = True                       # nothing heard since the start: show the list, once
            if self.ui.page == "live":
                self.open_sources()
        learning = app.midi.learning
        busy = app.audio.busy
        if not self._no_signal and not learning and not busy:
            return
        b = r.cut_top(p(60), p(12))
        k.box(b, T.mix(T.BG, T.WARN, .16), 10, border=T.WARN, border_alpha=.6)
        k.icon(b.x + p(26), b.cy, "midi" if learning else "warn", T.LG, T.WARN)
        x = b.x + p(52)
        if learning:
            k.text(x, b.cy - p(10), t("midi_learn") + ": " + self.ui.label_of(learning), T.MD, T.TEXT, True)
            k.text(x, b.cy + p(10), t("midi_waiting") if app.midi.devices else t("midi_none"), T.SM, T.DIM)
            if k.button("mcancel", Rect(b.r - p(124), b.cy - p(18), p(112), p(36)), t("cancel")).clicked:
                app.midi.learning = None
            return
        demo = Rect(b.r - p(124), b.cy - p(18), p(112), p(36))
        src = Rect(demo.x - p(136), demo.y, p(128), demo.h)
        title = t("busy_title") if busy else t("no_signal")
        k.text(x, b.cy, title, T.MD, T.WARN, True)
        x += k.measure(title, T.MD, True) + p(20)
        tw = src.x - x - p(20)
        if busy:
            other = app.audio.name if app.audio.last.signal and app.audio.name else ""
            text = t("busy_using", dev=busy.name, other=other) if other else t("busy_waiting", dev=busy.name)
        else:
            text = t("exclusive" if app.audio.exclusive else "no_signal_help")
        px = k._size(T.SM)
        th = k.extent(text, T.SM, wrap=tw)[1]
        k.dl.add_text(k.font(False), px, V2(round(x), round(b.cy - th / 2)), rgba(T.TEXT), text, tw)
        if k.button("nssrc", src, t("busy_fix" if busy else "choose_source"), primary=True, color=T.WARN).clicked:
            self.open_sources()
        if k.button("nsdemo", demo, t("use_demo")).clicked:
            app.set_audio_source("demo")

    # -- transport --------------------------------------------------------------------------
    def transport(self, r):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        a = app.audio.last
        k.dl.add_rect_filled(V2(r.x, r.y), V2(r.r, r.b), rgba(T.PANEL))
        k.dl.add_line(V2(r.x, r.y), V2(r.r, r.y), rgba(T.LINE))
        r = r.inset(p(16), p(16))
        # BPM
        b = r.cut_left(p(112), p(8))
        h = k.hit("bpm", b)
        locked = bool(app.audio.analyzer and app.audio.analyzer.locked_bpm) and not app.audio.is_demo
        pulse = max(0.0, 1 - a.beat_phase * 3) if a.signal else 0.0
        if h.hovered:
            k.box(b, T.RAISED, 8)
        k.text(b.x + p(4), b.cy - p(8), f"{a.bpm:.1f}", T.HUGE, T.mix(T.TEXT, T.ACCENT, pulse * .8) if a.signal else T.MUTED, True)
        k.text(b.x + p(5), b.b - p(6), t("bpm"), T.XS, T.MUTED, True)
        lo, hi = app.genre.bpm
        k.text(b.x + p(34), b.b - p(6), f"{lo}–{hi}", T.XS, T.DIM if lo <= a.bpm <= hi else T.MUTED)
        if locked:
            k.icon(b.r - p(12), b.b - p(7), "lock", 10, T.ACCENT)
        if h.clicked:
            self.ui.popup("bpm", b.x, b.y - p(20))
        for key, icon, tip, keyname in (("tap", None, "tip_tap", "space"), ("resync", None, "tip_resync", "backspace")):
            c = r.cut_left(p(68), p(8))
            if k.button(key, c, t(key), size=T.SM).pressed:
                app.controls[key].press()
            k.tip(t(tip), t(keyname))
            self.ui.mark(key, c)
        # beat and phrase
        r.cut_left(p(8))
        c = r.cut_left(min(p(280), max(p(150), r.w * .17)), p(20))
        beat = int(a.bar_phase * 4) % 4
        top = Rect(c.x, c.y + p(2), c.w, p(26))
        for i, d in enumerate(top.columns(4, p(6))):
            on = a.signal and i == beat
            glow = (1 - a.beat_phase) if on else 0.0
            k.box(d, T.mix(T.RAISED, T.ACCENT if i == 0 else T.TEXT, glow), 6)
            k.text(d.cx, d.cy, str(i + 1), T.SM, T.ON_ACCENT if glow > .35 else T.MUTED, True, 0.5)
        bars = int(a.phrase_phase * 16) % 16
        line = Rect(c.x, top.b + p(8), c.w, p(6))
        for i, d in enumerate(line.columns(16, p(3))):
            k.box(d, (T.TEXT if i == bars else T.mix(T.MUTED, T.PANEL, .3)) if i <= bars and a.signal else "#2a2e36", 2)
        k.text(c.x, c.b - p(5), f"{t('phrase')} {bars + 1}/16" if a.signal else t("phrase"), T.XS, T.MUTED)
        k.text(c.r, c.b - p(5), t("state_" + app.pilot.state), T.XS, T.WARN if app.pilot.state == "buildup" else T.DIM, True, 1.0)
        # right: safety buttons
        for key, icon, color in (("panic", "undo", T.TEXT), ("freeze", "snow", "#6fb7ff"), ("blackout", "power", T.DANGER)):
            c = r.cut_right(p(84), p(8))
            on = {"blackout": app.blackout, "freeze": app.freeze}.get(key, False)
            fg = "#ffffff" if key == "blackout" else T.ON_ACCENT
            if k.button(key, c, t(key), icon, on=on, color=color, on_text=fg, stacked=True).clicked:
                app.controls[key].press()
            k.tip(t("tip_" + key), {"blackout": "B", "freeze": "G", "panic": "P"}[key])
            self.ui.mark(key, c)
        r.cut_right(0, p(16))
        self._source(r.cut_left(min(p(260), max(p(200), r.w * .36)), p(20)), a)
        self._tone(r.cut_left(min(p(520), r.w), p(24)), a)
        self._spectrum(r, a)

    def _source(self, r, a):
        """The way into the source list, with the raw level of what is being heard."""
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        hub = app.audio
        h = k.hit("source", r)
        hov = k.anim("source", float(h.hovered))
        bad = hub.is_demo or not a.signal or bool(hub.busy)
        k.box(r, T.mix(T.RAISED, T.HOVER, hov), 8, border=T.WARN if bad else T.ACCENT, border_alpha=.75 if bad else .45 + .4 * hov)
        x, w = r.x + p(12), r.w - p(24)
        k.icon(x + p(7), r.y + p(15), "warn" if bad else "speaker", T.SM, T.WARN if bad else T.ACCENT)
        k.text(x + p(24), r.y + p(15), t("source"), T.XS, T.DIM, True)
        k.icon(r.r - p(16), r.y + p(15), "up", 10, T.mix(T.DIM, T.TEXT, hov))
        k.text(x, r.y + p(35), t("source_demo") if hub.is_demo else hub.name or t("searching"), T.MD, T.TEXT, True, max_w=w)
        status = (t("source_demo_note") if hub.is_demo else t("busy_short", dev=hub.busy.name) if hub.busy
                  else t("no_signal") if bad else t("listening"))
        k.text(x, r.y + p(54), status, T.XS, T.WARN if bad else T.DIM, bad)
        if not hub.is_demo:
            sx = x + k.measure(status, T.XS, True) + p(10)
            self._meter(Rect(sx, r.y + p(51), r.r - p(12) - sx, p(6)), hub.rms)
        if h.clicked:
            self.open_sources()
        k.tip(t("tip_source"))

    def open_sources(self, x=None, y=None):
        """Next to the button that is always at the bottom, or where asked."""
        d, p = imgui.get_io().display_size, self.k.px
        self.ui.popup("sources", min(d.x * .36, d.x - p(560)) if x is None else x, d.y - p(116) if y is None else y)

    def _meter(self, r, rms, color=T.ACCENT):
        """Level in decibels, -60 to -5."""
        k = self.k
        k.box(r, "#2d323b", 3)
        v = min(1.0, max(0.0, (20 * math.log10(max(rms or 0.0, 1e-6)) + 60) / 55))
        if v > 0.01:
            k.box(Rect(r.x, r.y, max(r.h, r.w * v), r.h), color, 3)

    def _tone(self, r, a):
        """Sensitivity of each part of the music, each with its live level."""
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        head = r.cut_top(p(16), p(6))
        k.text(head.x, head.cy, t("sensitivity"), T.XS, T.DIM, True)
        tone = app.project["audio"]["tone"]
        if any(v != 1.0 for v in tone.values()):
            w = k.measure(t("reset"), T.XS, True) + p(12)
            b = Rect(head.r - w, head.y - p(4), w, head.h + p(8))
            h = k.hit("tonereset", b)
            k.text(b.r, b.cy, t("reset"), T.XS, T.TEXT if h.hovered else T.MUTED, True, 1.0)
            if h.clicked:
                app.reset_tone()
        levels = dict(overall=a.level, bass=max(a.bass, a.kick), mid=max(a.mid, a.snare), high=max(a.high, a.hat))
        for key, c in zip(TONES, r.columns(4, p(16))):
            cid, v0 = "tone." + key, tone[key]
            ghost = app.midi.ghost.get(cid)
            _h, v = k.slider(cid, Rect(c.x, c.y + p(13), c.w, p(22)), v0, 0.0, 3.0, default=1.0)
            label, value = t("tone_" + key), f"{v0 * 100:.0f}%"
            if k.measure(label, T.XS, True) + k.measure(value, T.XS, True) + p(6) <= c.w:
                k.text(c.x, c.y + p(6), label, T.XS, T.TEXT, True)
                k.text(c.r, c.y + p(6), value, T.XS, T.TEXT if v0 != 1 else T.DIM, True, 1.0)
            else:                                          # narrow window: the number while touching it
                show = value if _h.hovered or _h.held else label
                k.text(c.x, c.y + p(6), k.fit(show, c.w, T.XS, True), T.XS, T.ACCENT if v0 != 1 else T.TEXT, True)
            if v is not None:
                if abs(v - 1.0) < 0.05 and not imgui.get_io().key_shift:      # easy to find normal again
                    v = 1.0
                app.set_tone(key, v)
            k.tip(t("tip_tone_" + key))
            if ghost is not None:
                x = c.x + c.w * ghost
                k.dl.add_line(V2(x, c.y + p(16)), V2(x, c.y + p(32)), rgba(T.WARN), p(2))
            line = Rect(c.x, c.y + p(41), c.w, p(6))
            k.box(line, "#2d323b", 3)
            lv = self._smooth[key] = max(min(1.0, levels[key]), self._smooth.get(key, 0.0) - k.dt * 2.5)
            if lv > .01:
                k.box(Rect(line.x, line.y, max(line.h, line.w * lv), line.h), "#8ad7ff", 3)
            self.ui.mark(cid, Rect(c.x, c.y, c.w, c.h))

    def _spectrum(self, r, a):
        if r.w < self.k.px(120):
            return
        k, p = self.k, self.k.px
        n = 48 if r.w > p(260) else 24
        spec = np.asarray(a.spectrum)[:len(a.spectrum) // n * n].reshape(n, -1).max(axis=1)
        if len(self._levels) != n:
            self._levels = np.zeros(n)
        self._levels = np.maximum(spec, self._levels - k.dt * 2.2)
        w = r.w / n
        for i in range(n):
            x, v = r.x + i * w, float(self._levels[i])
            bh = max(p(2), min(1.0, v) * r.h)
            k.dl.add_rect_filled(V2(x, r.b - bh), V2(x + w * .62, r.b), rgba(T.mix("#3a404b", T.ACCENT, min(1, v * 1.15))), p(1.5))

    # -- popups ---------------------------------------------------------------------------------
    def source_menu(self, c):
        """Every device with its live level: the one that moves has the music."""
        from ..audio.capture import SILENCE, Meters
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        hub = app.audio
        if self.meters is None:
            self.meters = Meters()
        self._meters_used = True
        m = self.meters
        self.ui._title(c, t("source"))
        if hub.busy:
            g, text = Rect(c.x + p(4), c.y, c.w - p(8), 0), t("busy_short", dev=hub.busy.name) + ".  " + t("busy_guide")
            h = k.extent(text, T.XS, False, g.w - p(24))[1]
            k.box(Rect(g.x, g.y, g.w, h + p(20)), T.mix(T.BG, T.WARN, .16), 8, border=T.WARN, border_alpha=.6)
            k.paragraph(g.x + p(12), g.y + p(10), g.w - p(24), text, T.XS, T.TEXT)
            c.cut_top(h + p(28))
        if k.row("sauto", c, t("source_auto"), "wand", on=hub.source is None, note=t("source_auto_note")).clicked:
            app.set_audio_source(None)
        items = m.items
        outs, ins = ([x for x in items if x[0].kind == kind] for kind in ("output", "input"))
        self.ui._title(c, t("outputs"))
        if m.error or not items:
            line = c.cut_top(p(34))
            k.text(line.x + p(12), line.cy, t("source_error" if m.error else "source_none" if m.ready else "searching_devices"),
                   T.SM, T.WARN if m.error or m.ready else T.DIM, max_w=line.w - p(24))
        for s, rms in outs[:9]:
            row = Rect(c.x, c.y, c.w, p(38))
            label = Rect(c.x, c.y, c.w - p(136), 1e4)
            if k.row("s" + s.id, c, "", on=hub.source == s.id, height=38).clicked:
                app.set_audio_source(s.id)
            on, here = hub.source == s.id, hub.source is None and hub.input.current is not None and hub.input.current.id == s.id
            playing = (rms or 0) > SILENCE
            k.icon(row.x + p(19), row.cy, "check" if on else "speaker", T.SM, T.ACCENT if on or here or playing else T.MUTED)
            note = f"  ·  {t('default')}" if s.is_default else ""
            k.text(row.x + p(38), row.cy, k.fit(s.name, label.w - p(48) - k.measure(note, T.SM), T.SM, True) + note, T.SM,
                   T.ACCENT if on else T.TEXT if playing or s.is_default else T.DIM, True)
            bar = Rect(row.r - p(126), row.cy - p(4), p(114), p(8))
            if m.problem(s):
                k.text(bar.r, bar.cy, t("source_busy"), T.XS, T.WARN, True, 1.0)
            else:
                self._meter(bar, rms)
        if ins:
            if k.row("sinputs", c, t("inputs"), "mic", note=f"{len(ins)}   " + ("\uf077" if self._inputs else "\uf078"),
                     on=any(hub.source == s.id for s, _ in ins)).clicked:
                self._inputs = not self._inputs
            for s, _ in ins[:6] if self._inputs else ():
                if k.row("s" + s.id, c, s.name, "check" if hub.source == s.id else None, on=hub.source == s.id, height=32).clicked:
                    app.set_audio_source(s.id)
        if k.row("sdemo", c, t("source_demo"), "music", on=hub.is_demo, note=t("source_demo_note")).clicked:
            app.set_audio_source("demo")
        c.cut_top(p(6))
        c.cut_top(k.paragraph(c.x + p(12), c.y, c.w - p(24), t("source_hint"), T.XS, T.MUTED) + p(6))

    def after_popups(self):
        """Devices are only metered while the list is on screen."""
        if self.meters is not None and not self._meters_used:
            self.meters.close()
            self.meters = None
        self._meters_used = False

    def bpm_menu(self, c):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        hub, an = app.audio, app.audio.analyzer
        self.ui._title(c, t("bpm"))
        locked = an.locked_bpm if an else None
        if k.row("lock", c, t("bpm_unlock" if locked else "bpm_lock"), "unlock" if locked else "lock", on=bool(locked)).clicked:
            hub.lock_bpm(None if locked else round(hub.last.bpm, 1))
        for key, f in (("bpm_double", 2), ("bpm_half", .5)):
            if k.row(key, c, t(key), note=f"{hub.last.bpm * f:.0f}").clicked:
                hub.lock_bpm(hub.last.bpm * f)
        line = c.cut_top(p(26))
        k.text(line.x + p(12), line.cy, t("offset"), T.SM, T.DIM)
        k.text(line.r - p(12), line.cy, f"{app.project['audio']['offset_ms']:.0f} ms", T.SM, T.TEXT, True, 1.0)
        line = c.cut_top(p(30))
        _h, v = k.slider("offset", Rect(line.x + p(12), line.y, line.w - p(24), line.h), app.project["audio"]["offset_ms"],
                         -100, 250, default=0.0)
        if v is not None:
            app.project["audio"]["offset_ms"] = round(v)
            app.project.touch()
            hub.apply()

    # -- overlays ---------------------------------------------------------------------------------
    def toasts(self, r):
        app, k, p = self.app, self.k, self.k.px
        now = time.monotonic()
        app.toasts = [x for x in app.toasts if now - x["t"] < (8 if x["warn"] else 4)]
        dl, y = imgui.get_foreground_draw_list(), r.b - p(8)
        for x in reversed(app.toasts):
            age = now - x["t"]
            life = 8 if x["warn"] else 4
            a = min(1.0, age / .15, (life - age) / .4)
            text = self.ui.t(x["key"], **x["fmt"])
            w = k.measure(text, T.MD, True) + p(56)
            b = Rect(r.cx - w / 2, y - p(40) + p(8) * (1 - min(1, age / .15)), w, p(40))
            dl.add_rect_filled(V2(b.x, b.y), V2(b.r, b.b), rgba("#262b33", a * .98), p(20))
            dl.add_rect(V2(b.x, b.y), V2(b.r, b.b), rgba(T.WARN if x["warn"] else "#414853", a), p(20), 1)
            dl.add_circle_filled(V2(b.x + p(22), b.cy), p(4), rgba(T.WARN if x["warn"] else T.ACCENT, a))
            px = k._size(T.MD)
            dl.add_text(k.font(True), px, V2(round(b.x + p(36)), round(b.cy - px / 2)), rgba(T.TEXT, a), text)
            y -= p(48)

    def splash(self, r, progress, label):
        k, p, t = self.k, self.k.px, self.ui.t
        if not self.art("logo", r.cx, r.cy - p(80), p(150), align=0.5):
            s = p(56)
            self.logo(r.cx - s * .42, r.cy - p(70), s)
            k.text(r.cx, r.cy, "NEXUM", T.HUGE, T.TEXT, True, 0.5)
        k.text(r.cx, r.cy + p(34), t("loading"), T.MD, T.DIM, align=0.5)
        bar = Rect(r.cx - p(160), r.cy + p(68), p(320), p(4))
        k.box(bar, "#262a32", 2)
        v = k.anim("splash", progress, 20)
        k.box(Rect(bar.x, bar.y, max(bar.h, bar.w * v), bar.h), T.ACCENT, 2)
        k.text(r.cx, bar.b + p(20), self.ui.n(label), T.SM, T.MUTED, align=0.5)

    def shortcut_sheet(self):
        k, p, t = self.k, self.k.px, self.ui.t
        d = imgui.get_io().display_size
        w, h = min(p(1080), d.x - p(40)), p(470)
        imgui.set_next_window_pos(V2(0, 0))
        imgui.set_next_window_size(d)
        imgui.push_style_color(imgui.Col_.window_bg, rgba("#000000", .72))
        f = imgui.WindowFlags_
        imgui.begin("sheet", None, f.no_decoration | f.no_move | f.no_saved_settings | f.no_nav)
        r = Rect((d.x - w) / 2, (d.y - h) / 2, w, h)
        k.box(r, T.PANEL, 14, border="#343a44")
        inner = r.inset(p(28), p(24))
        head = inner.cut_top(p(32), p(20))
        k.text(head.x, head.cy, t("help"), T.XL, T.TEXT, True)
        close = k.button("sheetx", head.cut_right(p(32)), icon="close", quiet=True)
        names = {n: t(n) for n in ("space", "enter", "backspace", "shift")}
        for (title, rows), c in zip(SHEET, inner.columns(3, p(32))):
            k.heading(c, t(title))
            for keys, label in rows:
                line = c.cut_top(p(34), p(2))
                keys = keys.format(**names)
                kw = k.measure(keys, T.SM, True) + p(18)
                k.box(Rect(line.x, line.cy - p(13), kw, p(26)), T.RAISED, 6, border="#343a44")
                k.text(line.x + kw / 2, line.cy, keys, T.SM, T.TEXT, True, 0.5)
                k.text(line.x + kw + p(12), line.cy, t(label).rstrip("."), T.SM, T.DIM, max_w=line.w - kw - p(12))
        m = imgui.get_io().mouse_pos
        if close.clicked or (imgui.is_mouse_clicked(0) and not r.contains(m) and not imgui.is_window_appearing()):
            self.ui.help = False
        imgui.end()
        imgui.pop_style_color()
