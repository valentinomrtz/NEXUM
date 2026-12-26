"""The performance page: preview and autopilot, styles and clips, inspector."""
import math
import time

from imgui_bundle import imgui

from ..core.palette import PALETTES
from ..genres import GENRES
from . import theme as T
from .controls import LOOK_RANGE
from .kit import V2, Rect
from .theme import rgba

LOOK_KNOBS = ("master", *LOOK_RANGE)
STATE_COLOR = dict(silence=T.MUTED, breakdown="#6fb7ff", groove=T.TEXT, buildup=T.WARN, drop=T.ACCENT)


def level(cls):
    """Scene energy tag: 0 calm, 1 medium, 2 intense."""
    lo, hi = cls.energy
    mid = lo * 0.6 + hi * 0.4
    return 0 if mid < 0.46 else 1 if mid < 0.6 else 2


class LivePage:
    def __init__(self, ui):
        self.ui, self.app, self.k = ui, ui.app, ui.k

    def draw(self, body):
        k, p = self.k, self.k.px
        side = min(p(480), max(p(312), body.w * 0.235))
        left = body.cut_left(side, p(12))
        right = body.cut_right(min(p(420), max(p(320), body.w * 0.29)), p(12))
        self._left(left)
        self._center(body)
        self._inspector(right)

    # -- left column -----------------------------------------------------------------
    def _left(self, r):
        p = self.k.px
        self._preview(r.cut_top(max(p(90), min(r.w * 9 / 16, r.h - p(102 + 172 + 108 + 36))), p(12)))
        tight = r.h < p(430)
        self._now(r.cut_top(p(102 if tight else 110), p(12)))
        self._pilot(r.cut_top(p(172 if tight else 176), p(12)))
        self._transition(r.cut_top(min(r.h, p(108)), p(12)))
        self.roomy = r.h > p(120)
        if self.roomy:
            self._looks(r)

    def _preview(self, r):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        k.box(r, "#000000", 10)
        k.contain(app.engine.output.tex, r, 10)
        k.box(r, None, 10, border=T.DANGER if app.blackout else T.LINE)
        x, y = r.x + p(10), r.y + p(18)

        def badge(text, color, fg):
            nonlocal x
            w = k.measure(text, T.XS, True) + p(16)
            k.box(Rect(x, y - p(10), w, p(20)), color, 5)
            k.text(x + w / 2, y, text, T.XS, fg, True, 0.5)
            x += w + p(6)
        if app.output.is_open:
            badge(t("on_air"), T.DANGER, "#ffffff")
        else:
            badge(t("preview"), "#23272f", T.DIM)
        if app.blackout:
            badge(t("blackout_on"), T.DANGER, "#ffffff")
        if app.freeze:
            badge(t("frozen"), "#6fb7ff", T.ON_ACCENT)

    def _now(self, r):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        k.box(r, T.PANEL, 10)
        r = r.inset(p(12), p(12))
        pilot, cur = app.pilot, app.engine.current
        top = r.cut_top(r.h - p(24), p(4))
        bh = p(40)
        b = Rect(top.r - p(128), top.cy - bh / 2, p(128), bh)
        nxt = app.engine.classes.get(pilot.next)
        if k.button("next", b, t("next"), "next").clicked:
            app.skip()
        k.tip(t("tip_next"), t("enter"))
        self.ui.mark("next", b)
        w = b.x - top.x - p(12)
        k.text(top.x, top.y + p(13), self.ui.n(cur.label) if cur else "–", T.XL, T.TEXT, True, max_w=w)
        sub = app.preset.name if app.preset else self.ui.n(cur.category) if cur else ""
        if pilot.enabled and nxt and not pilot.hold:
            sub = f"{t('next')}: {self.ui.n(nxt.label)}"
        k.text(top.x, top.y + p(37), sub, T.SM, T.DIM, max_w=w)
        bar = Rect(r.x, r.y + p(1), r.w, p(4))
        k.box(bar, "#2d323b", 2)
        on = pilot.enabled and not pilot.hold
        if on:
            k.box(Rect(bar.x, bar.y, max(bar.h, bar.w * pilot.progress), bar.h), T.ACCENT, 2)
        note = (t("bars_of", a=min(int(pilot.elapsed) + 1, pilot.length), b=pilot.length) if on else
                t("hold") if pilot.enabled else t("autopilot_off"))
        k.text(r.x, bar.b + p(9), note, T.XS, T.MUTED)
        k.text(r.r, bar.b + p(9), t("state_" + pilot.state), T.XS, STATE_COLOR[pilot.state], True, 1.0)

    def _pilot(self, r):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        pilot, ap = app.pilot, app.project["autopilot"]
        glow = k.anim("pilotglow", float(pilot.enabled))
        k.box(r, T.PANEL, 10, border=T.mix(T.LINE, T.ACCENT, glow * 0.55), border_alpha=0.3 + glow * 0.7)
        r = r.inset(p(12))
        head = r.cut_top(p(24), p(12))
        k.icon(head.x + p(9), head.cy, "robot", T.MD, T.ACCENT if pilot.enabled else T.MUTED)
        k.text(head.x + p(28), head.cy, t("autopilot"), T.MD, T.TEXT, True)
        if k.switch("autopilot", head.r, head.cy, pilot.enabled).clicked:
            app.set_autopilot(not pilot.enabled)
        k.tip(t("tip_autopilot"), "A")
        self.ui.mark("autopilot", Rect(head.r - p(44), head.y, p(44), head.h))
        k.text(r.x, r.y + p(5), t("change_every"), T.XS, T.MUTED, True)
        r.cut_top(p(18))
        row = r.cut_top(p(34), p(16))
        hold = row.cut_right(p(108), p(8))
        v = k.segmented("bars", row, [(0, t("auto")), (8, "8"), (16, "16"), (32, "32"), (64, "64")], ap["bars"])
        if v is not None:
            app.set_pilot_option("bars", v)
        if k.button("hold", hold, t("hold"), "lock" if pilot.hold else "unlock", on=pilot.hold, color=T.WARN).clicked:
            app.set_hold(not pilot.hold)
        k.tip(t("tip_hold"), "H")
        self.ui.mark("hold", hold)
        for c, key in zip(r.columns(2, p(24)), ("modulate", "fx")):
            k.text(c.x, c.y + p(6), t("motion" if key == "modulate" else "auto_fx"), T.SM, T.DIM)
            k.text(c.r, c.y + p(6), f"{ap[key] * 100:.0f}", T.SM, T.TEXT, True, 1.0)
            _h, v = k.slider("ap" + key, Rect(c.x, c.y + p(18), c.w, p(22)), ap[key], 0.0, 1.0,
                             default=0.5 if key == "modulate" else 1.0)
            if v is not None:
                app.set_pilot_option(key, round(v, 3))

    def _transition(self, r):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        tr = app.project["transition"]
        k.box(r, T.PANEL, 10)
        r = r.inset(p(12))
        head = r.cut_top(p(34), p(16) if r.h > p(80) else p(8))
        k.text(head.x, head.cy, t("transition"), T.MD, T.TEXT, True)
        b = Rect(head.x + head.w * 0.42, head.y, head.w * 0.58, head.h)
        if k.button("trname", b, self.ui.n(tr["name"]) if tr["name"] else t("auto"), "shuffle").clicked:
            self.ui.popup("transitions", b.x, b.b + p(4))
        self.ui.mark("transition.next", b)
        v = k.segmented("trbeats", r.cut_top(p(34)), [(0, t("auto")), (-1, t("cut")), (2, "2"), (4, "4"), (8, "8"), (16, "16"),
                                                      (32, "32")], tr["beats"])
        if imgui.is_mouse_hovering_rect(V2(r.x, r.y - p(36)), V2(r.r, r.y)):
            k.tip(t("length_beats"))
        if v is not None:
            tr["beats"] = v
            app.project.touch()

    def _looks(self, r):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        k.box(r, T.PANEL, 10)
        r = r.inset(p(12))
        head = r.cut_top(p(30), p(10))
        k.text(head.x, head.cy, t("my_looks"), T.MD, T.TEXT, True)
        b = head.cut_right(p(128))
        if k.button("looksave", b, t("look_save"), "plus").clicked:
            app.save_look()
        k.tip(t("no_looks"), "Ctrl + S")
        looks = app.project["looks"]
        if not looks:
            k.paragraph(r.x, r.y, r.w, t("no_looks"), T.SM, T.MUTED)
            return
        c = k.begin_scroll("looks", r)
        y0, cols = c.y, 2
        w = (c.w - p(8)) / cols
        for i, x in enumerate(looks):
            cell = Rect(c.x + (i % cols) * (w + p(8)), y0 + (i // cols) * p(48), w, p(40))
            self._look_chip(i, x, cell)
        k.end_scroll(y0 + math.ceil(len(looks) / cols) * p(48))

    def _look_chip(self, i, x, r):
        k, app, p = self.k, self.app, self.k.px
        on = app.look_index == i
        h = k.hit(f"look{i}", r)
        hov = k.anim(f"look{i}", float(h.hovered))
        k.box(r, T.mix(T.RAISED, T.HOVER, hov), 8, border=T.ACCENT if on else None)
        self._swatch(Rect(r.x + p(8), r.y + p(10), p(10), r.h - p(20)), x.get("palette"), 3)
        k.text(r.x + p(28), r.cy, x["name"], T.SM, T.TEXT, True, max_w=r.w - p(36))
        if h.clicked:
            app.recall_look(i)
        if h.right:
            self.ui.context(f"user.{i + 1}", look=i)
        self.ui.mark(f"user.{i + 1}", r, menu=False)

    # -- centre ------------------------------------------------------------------------
    def _center(self, r):
        p = self.k.px
        self._genres(r)
        self._presets(r.cut_top(p(60), p(12)))
        self._grid(r)

    def _genres(self, r):
        k, app, p = self.k, self.app, self.k.px
        rows = 1 if r.w / len(GENRES) >= p(112) else 2
        n = math.ceil(len(GENRES) / rows)
        items = list(GENRES.values())
        for j in range(rows):
            line = r.cut_top(p(56 if rows == 1 else 42), p(12) if j == rows - 1 else p(8))
            for i, (g, c) in enumerate(zip(items[j * n:(j + 1) * n], line.columns(n, p(8)))):
                key, on = "genre." + g.key, app.genre.key == g.key
                h = k.hit(key, c)
                act, hov = k.anim(key + "o", float(on), 10), k.anim(key, float(h.hovered))
                a, b = g.colors
                k.box(c, T.mix(T.PANEL, T.HOVER, hov), 10)
                k.box(c, T.mix(a, b, 0.25), 10, alpha=0.09 + 0.17 * act)
                k.box(c, None, 10, border=T.mix(T.LINE, a, max(act, hov * .4)), border_w=1 + act)
                bw = c.w - p(24)
                bar = Rect(c.x + p(12), c.b - p(10), bw, p(3))
                self.k.dl.add_rect_filled_multi_color(V2(bar.x, bar.y), V2(bar.r, bar.b), rgba(a, .45 + .55 * act),
                                                      rgba(b, .45 + .55 * act), rgba(b, .45 + .55 * act),
                                                      rgba(a, .45 + .55 * act))
                name, _, tail = g.label.partition(" · ")
                k.text(c.cx, c.cy - p(4 if rows == 2 or not tail else 11), name, T.MD, T.mix(T.DIM, T.TEXT, max(.6, act, hov)),
                       True, 0.5, max_w=c.w - p(10))
                if tail and rows == 1:
                    k.text(c.cx, c.cy + p(5), tail, T.XS, T.MUTED, align=0.5)
                if h.clicked:
                    app.set_genre(g.key)
                k.tip(f"{g.label} · {g.bpm[0]}–{g.bpm[1]} BPM", f"F{j * n + i + 1}")
                self.ui.mark(key, c)

    def _presets(self, r):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        if not self.roomy:                               # otherwise they have their own panel on the left
            side = r.cut_right(p(132), p(8))
            top = side.cut_top((side.h - p(6)) / 2, p(6))
            if k.button("mylooks", top, f"{t('my_looks')}  {len(app.project['looks']) or ''}", "star").clicked:
                self.ui.popup("looks", top.x, top.b + p(4))
            if k.button("savelook", side, t("look_save"), "plus").clicked:
                app.save_look()
            k.tip(t("no_looks"), "Ctrl + S")
        for i, (pr, c) in enumerate(zip(app.genre.presets, r.columns(4, p(8)))):
            on = app.preset is pr
            h = k.hit(f"preset{i}", c)
            hov, act = k.anim(f"preset{i}", float(h.hovered)), k.anim(f"preset{i}o", float(on))
            self._thumb(pr.scene, c, 10, .62 + .38 * max(hov, act))
            self._shade(c, c.h * .8, 10)
            k.text(c.x + p(10), c.b - p(14), pr.name, T.SM, T.TEXT, True, max_w=c.w - p(16))
            self._swatch(Rect(c.r - p(46), c.y + p(8), p(38), p(8)), pr.palette, 3)
            if act > .01:
                k.box(c, None, 10, border=T.ACCENT, border_w=2, border_alpha=act)
            if h.clicked:
                app.play_preset(i)
            k.tip(f"{pr.name} · {self.ui.n(app.engine.classes[pr.scene].label)} · {pr.palette}", "QWER"[i])
            self.ui.mark(f"preset.{i + 1}", c)

    def _shade(self, r, h, radius):
        """Dark gradient at the bottom of a picture, so text on it reads."""
        k, dl = self.k, self.k.dl
        lip = r.b - round(r.b - k.px(radius))                    # whole pixels: no seam between the two shapes
        dl.add_rect_filled_multi_color(V2(r.x, r.b - h), V2(r.r, r.b - lip), *[rgba("#000000", a) for a in (0, 0, .8, .8)])
        dl.add_rect_filled(V2(r.x, r.b - lip), V2(r.r, r.b), rgba("#000000", .8), lip, imgui.ImDrawFlags_.round_bottom)

    def _swatch(self, r, palette, radius=4):
        k, cols = self.k, PALETTES.get(palette, ("#222222",) * 5)[1:4]
        if r.w >= r.h:
            f = imgui.ImDrawFlags_
            for c, col, side in zip(r.columns(3, 0), cols, (f.round_left, f.round_none, f.round_right)):
                k.dl.add_rect_filled(V2(c.x, c.y), V2(c.r + (0.5 if side != f.round_right else 0), c.b), rgba(col),
                                     k.px(radius), side)
        else:
            for i, col in enumerate(cols):
                k.box(Rect(r.x, r.y + r.h / 3 * i, r.w, r.h / 3 + 0.5), col, 0)

    def _thumb(self, name, r, radius, alpha=1.0):
        """Scene thumbnail, or a palette gradient while there is none."""
        k, cls = self.k, self.app.engine.classes[name]
        tex = self.ui.thumbs.get(name)
        if tex is not None:
            k.picture(tex, r, radius, alpha=alpha)
            return
        pal = PALETTES[cls.palettes[0] if cls.palettes and cls.palettes[0] in PALETTES else "Ultraviolet"]
        k.box(r, T.mix(pal[1], "#101216", .55), radius, alpha=alpha)
        k.icon(r.cx, r.cy, "wave", min(26, r.h / k.scale * .4), pal[3], 0.6 * alpha)

    def _groups(self):
        out = {}
        for n in self.app.scene_order:
            out.setdefault(self.app.engine.classes[n].category, []).append(n)
        return out

    def _grid(self, r):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        k.box(r, T.PANEL, 10)
        r = r.inset(p(12))
        gap, cap = p(8), p(20)
        total = len(app.scene_order)

        def rows(n):
            return math.ceil(total / n)
        best = max(range(2, 9), key=lambda n: min((r.w - gap * (n - 1)) / n,
                                                  ((r.h - rows(n) * (cap + gap) + gap) / rows(n)) * 16 / 9, p(300)))
        w = min((r.w - gap * (best - 1)) / best, max(p(118), min(p(300), ((r.h - rows(best) * (cap + gap) + gap)
                                                                          / rows(best)) * 16 / 9)))
        fit = (w * 9 / 16 + cap + gap) * rows(best) - gap <= r.h + 1
        c = k.begin_scroll("grid", r)
        if not fit:
            w = (c.w - gap * (best - 1)) / best
        else:
            gap_x = (r.w - w * best) / max(1, best - 1)                  # fill the width exactly
            gap = min(gap_x, p(20)) if best > 1 else gap
            w = (r.w - gap * (best - 1)) / best
        h = min(w * 9 / 16, max(p(60), (r.h + p(8)) / rows(best) - cap - p(8)) if fit else 1e9)
        i, pool = 0, app.pilot.pool()
        for cat, names in self._groups().items():
            j = 0
            while j < len(names):                                        # one caption per row the group touches
                col, row = i % best, i // best
                n = min(len(names) - j, best - col)
                x, y = c.x + col * (w + gap), c.y + row * (h + cap + p(8))
                span = n * w + (n - 1) * gap
                if j == 0:
                    k.text(x, y + p(8), self.ui.n(cat), T.XS, T.DIM, True, max_w=span)
                for m in range(n):
                    self._clip(names[j + m], Rect(x + m * (w + gap), y + cap, w, h), i + m, names[j + m] in pool)
                i, j = i + n, j + n
        k.end_scroll(c.y + rows(best) * (h + cap + p(8)) - p(10))

    def _clip(self, name, r, index, in_pool):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        cls, pilot = app.engine.classes[name], app.pilot
        broken, out = name in app.engine.broken, name in pilot.exclude
        live = app.engine.current is not None and app.engine.current.name == name
        nxt = pilot.enabled and not pilot.hold and pilot.next == name and not live
        eye = Rect(r.r - p(32), r.y + p(4), p(28), p(28))
        imgui.set_next_item_allow_overlap()
        h = k.hit("clip." + name, r)
        over_eye = h.hovered and eye.contains(imgui.get_io().mouse_pos)
        hov = k.anim("clip" + name, float(h.hovered))
        show = k.anim("clipa" + name, 0.25 if out or broken else 1.0 if in_pool or live or h.hovered else 0.5)
        k.box(r, "#000000", 8)
        if live:
            k.picture(app.engine.output.tex, r, 8, flip=True)
        else:
            self._thumb(name, r, 8, show)
        self._shade(r, min(r.h * .55, p(44)), 8)
        lv = level(cls)
        k.text(r.x + p(9), r.b - p(13), self.ui.n(cls.label), T.SM if r.w < p(170) else T.MD,
               T.mix(T.DIM, T.TEXT, max(show, hov)), True, max_w=r.w - p(38))
        for i in range(3):                                               # energy tag
            bh = p(4 + 3 * i)
            k.dl.add_rect_filled(V2(r.r - p(20) + i * p(5), r.b - p(8) - bh), V2(r.r - p(17) + i * p(5), r.b - p(8)),
                                 rgba(T.TEXT if i <= lv else "#555b66", .95), p(1))
        if live or nxt:
            text = t("on_air" if live else "next_up")
            bw = k.measure(text, T.XS, True) + p(14)
            tag = Rect(r.x + p(7), r.y + p(7), bw, p(19))
            k.box(tag, T.ACCENT if live else "#101216", 5, border=None if live else T.TEXT, border_alpha=.7)
            k.text(tag.cx, tag.cy, text, T.XS, T.ON_ACCENT if live else T.TEXT, True, 0.5)
        elif index < 20:
            key = ("⇧" if index >= 10 else "") + str((index + 1) % 10)
            k.text(r.x + p(9), r.y + p(14), key.replace("⇧", "+"), T.XS, T.TEXT, True, alpha=.35 + .5 * hov)
        if live:
            k.box(r, None, 8, border=T.ACCENT, border_w=2.5)
            if pilot.enabled and not pilot.hold:
                k.dl.add_rect_filled(V2(r.x + p(8), r.b - p(4)), V2(r.x + p(8) + (r.w - p(16)) * pilot.progress, r.b - p(2)),
                                     rgba(T.ACCENT), p(1))
        elif nxt:
            pulse = .55 + .45 * math.cos(time.monotonic() * 3)
            k.box(r, None, 8, border=T.TEXT, border_w=1.5, border_alpha=.35 + .5 * pulse * pilot.progress + .1)
        elif hov > .01:
            k.box(r, None, 8, border=T.TEXT, border_alpha=.35 * hov)
        if (h.hovered or out) and not broken:
            k.box(eye, "#101216", 7, .85 if over_eye else .6)
            k.icon(eye.cx, eye.cy, "eye_off" if out else "eye", T.SM, T.TEXT if over_eye or out else T.DIM)
        if h.clicked and not broken:
            if over_eye:
                app.set_exclude(name, not out)
            else:
                app.launch(name)
        if broken:
            k.tip(t("broken"))
        elif over_eye:
            k.tip(t("include" if out else "exclude"))
        if h.right:
            self.ui.context("clip." + name, clip=name)
        self.ui.mark("clip." + name, r, menu=False)

    # -- inspector -----------------------------------------------------------------------
    def _inspector(self, r):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        k.box(r, T.PANEL, 10)
        r = r.inset(p(14), p(12))
        s = app.engine.current
        n = len(s.params) if s else 5
        cols = 6 if n == 6 else 5
        krows = max(1, math.ceil(n / cols))
        fxr = math.ceil(len(app.fx_defs) / 4)
        squeeze = (r.h / k.scale - 4 * 24 - 3 * 14 - 6 - (fxr - 1) * 6 - 6) / ((krows + 2) * 84 + 2 * 32 + fxr * 48)
        q = min(1.2, max(0.72, squeeze))
        c = k.begin_scroll("insp", r)
        kh, sep = p(84 * q), p(14)

        head = k.heading(c, f"{t('knobs')} · {self.ui.n(s.label)}" if s else t("knobs"))
        self._text_button("resetp", head, t("reset"), app.reset_params)
        grid = c.cut_top(kh * krows, sep)
        for i in range(n if s else 0):
            pr = s.params[i]
            cell = Rect(grid.x + (i % cols) * grid.w / cols, grid.y + (i // cols) * kh, grid.w / cols, kh - p(4))
            base = app.base[s.name][pr.key]
            sid = f"scene.{i + 1}"
            h, v = k.knob(sid, cell.inset(p(2), 0), self.ui.n(pr.label), base, pr.lo, pr.hi,
                          f"{(base - pr.lo) / (pr.hi - pr.lo) * 100:.0f}", live=getattr(s.p, pr.key), default=pr.default,
                          ghost=app.midi.ghost.get(sid))
            if v is not None:
                app.set_param(pr.key, v)
            self.ui.mark(sid, cell)

        k.heading(c, t("palette"), app.engine.palette_name)
        names = app.palettes
        ph, pc = p(30 * q), math.ceil(len(names) / 2)
        grid = c.cut_top(2 * ph + p(6), sep)
        for i, name in enumerate(names):
            w = (grid.w - (pc - 1) * p(6)) / pc
            cell = Rect(grid.x + (i % pc) * (w + p(6)), grid.y + (i // pc) * (ph + p(6)), w, ph)
            on = app.engine.palette_name == name
            h = k.hit("palette." + name, cell)
            hov = k.anim("pal" + name, float(h.hovered or on))
            self._swatch(cell.inset(p(3 - hov * 1.5)), name)
            if on:
                k.box(cell.inset(-p(1.5)), None, 6, border=T.ACCENT, border_w=2)
            if h.clicked:
                app.set_palette(name)
            k.tip(name)
            self.ui.mark("palette." + name, cell)

        head = k.heading(c, t("look"))
        self._text_button("resetl", head, t("reset"), app.reset_look)
        grid = c.cut_top(2 * kh, sep)
        for i, key in enumerate(LOOK_KNOBS):
            cid = "master" if key == "master" else "look." + key
            ctl = app.controls[cid]
            cell = Rect(grid.x + (i % 5) * grid.w / 5, grid.y + (i // 5) * kh, grid.w / 5, kh - p(4))
            v0 = ctl.get()
            default = app.genre.look.get(key, ctl.default)
            h, v = k.knob(cid, cell.inset(p(2), 0), t(key), v0, ctl.lo, ctl.hi, f"{v0 * 100:.0f}",
                          live=app._look[key] if app.preset and key in app._look else None,
                          default=default, ghost=app.midi.ghost.get(cid))
            if v is not None:
                ctl.set(v)
            self.ui.mark(cid, cell)

        head = k.heading(c, t("effects"))
        self._text_button("clearfx", head, t("fx_clear"), app.fx_user.clear)
        sync = app.project["fx_sync"]
        sw = Rect(head.r - p(54) - p(84), head.y - p(3), p(80), head.h + p(6))
        h = k.hit("fxsync", sw)
        k.dl.add_circle_filled(V2(sw.x + p(12), sw.cy), p(3.5), rgba(T.ACCENT if sync else "#454c58"))
        k.text(sw.x + p(22), sw.cy, t("fx_sync"), T.XS, T.TEXT if sync or h.hovered else T.MUTED, True)
        if h.clicked:
            app.project["fx_sync"] = not sync
        k.tip(t("tip_sync"))
        fh = p(48 * q)
        grid = c.cut_top(fxr * (fh + p(6)))
        for i, d in enumerate(app.fx_defs):
            w = (grid.w - 3 * p(6)) / 4
            self._fx(d, Rect(grid.x + (i % 4) * (w + p(6)), grid.y + (i // 4) * (fh + p(6)), w, fh))
        k.end_scroll(c.y - p(8))

    def _text_button(self, key, head, label, fn):
        k, p = self.k, self.k.px
        w = k.measure(label, T.XS, True) + p(12)
        r = Rect(head.r - w, head.y - p(3), w, head.h + p(6))
        h = k.hit(key, r)
        k.text(r.r, r.cy, label, T.XS, T.TEXT if h.hovered else T.MUTED, True, 1.0)
        if h.clicked:
            fn()

    def _fx(self, d, r):
        k, app, p, t = self.k, self.app, self.k.px, self.ui.t
        cid, user = "fx." + d.key, app.fx_user.get(d.key, 0.0)
        shown, amount = app.fx_live.get(d.key, 0.0), app.fx_amount(d.key)
        h = k.hit(cid, r)
        dragged = k.dragged(cid)
        v = k.drag_value(cid, h, user if user > 0 else amount, 0.0, 1.0, 140)
        if v is not None:
            app.set_fx(d.key, max(v, 0.0))
        elif d.momentary:
            if h.pressed:
                app.set_fx(d.key, amount)
        elif h.clicked and dragged < p(3):
            app.set_fx(d.key, 0.0 if user > 0 else amount)
        if d.momentary and h.released:
            app.set_fx(d.key, 0.0)
        hov, on = k.anim(cid + "h", float(h.hovered)), user > 0
        k.box(r, T.mix(T.RAISED, T.HOVER, hov), 7)
        if shown > 0.01:
            fill = Rect(r.x, r.y, max(p(7), r.w * shown), r.h)
            k.box(fill, T.ACCENT if on else T.TEXT, 7, alpha=.26 if on else .10)
        if on:
            k.box(r, None, 7, border=T.ACCENT, border_w=1.5)
        bar = Rect(r.x + p(8), r.b - p(8), r.w - p(16), p(3))
        k.box(bar, "#343a44", 1.5)
        level_ = shown if shown > .01 else amount
        k.box(Rect(bar.x, bar.y, max(bar.h, bar.w * level_), bar.h), T.ACCENT if on else T.TEXT if shown > .01 else "#454c58", 1.5)
        name = self.ui.n(d.label)
        k.text(r.x + p(8), r.cy - p(4), name, T.SM if k.measure(name, T.SM, True) < r.w - p(12) else T.XS, T.TEXT if on or hov > .5 else T.mix(T.DIM, T.TEXT, .45), True,
               max_w=r.w - p(12))
        if d.momentary:                                    # ring = hold to play
            k.dl.add_circle(V2(r.r - p(9), r.y + p(9)), p(3), rgba(T.ACCENT if on else T.MUTED), 0, p(1.5))
        ghost = app.midi.ghost.get(cid)
        if ghost is not None:
            x = bar.x + bar.w * ghost
            k.dl.add_line(V2(x, bar.y - p(4)), V2(x, bar.b + p(3)), rgba(T.WARN), p(2))
        if not h.held:
            k.tip(t("tip_fx_hold" if d.momentary else "tip_fx"), self.ui.fx_keys.get(d.key))
        self.ui.mark(cid, r)
