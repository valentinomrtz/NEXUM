"""Widgets. Everything is drawn by hand on ImGui draw lists; ImGui only
provides input, text, clipping, scrolling and popups."""
import math
from dataclasses import dataclass

from imgui_bundle import imgui

from . import theme as T
from .theme import ICONS, rgba

V2 = imgui.ImVec2


@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def r(self):
        return self.x + self.w

    @property
    def b(self):
        return self.y + self.h

    @property
    def cx(self):
        return self.x + self.w / 2

    @property
    def cy(self):
        return self.y + self.h / 2

    def inset(self, dx, dy=None):
        dy = dx if dy is None else dy
        return Rect(self.x + dx, self.y + dy, self.w - 2 * dx, self.h - 2 * dy)

    # cut_* removes a strip (plus a gap) from this rect and returns it
    def cut_top(self, h, gap=0):
        out = Rect(self.x, self.y, self.w, h)
        self.y, self.h = self.y + h + gap, self.h - h - gap
        return out

    def cut_bottom(self, h, gap=0):
        self.h -= h + gap
        return Rect(self.x, self.b + gap, self.w, h)

    def cut_left(self, w, gap=0):
        out = Rect(self.x, self.y, w, self.h)
        self.x, self.w = self.x + w + gap, self.w - w - gap
        return out

    def cut_right(self, w, gap=0):
        self.w -= w + gap
        return Rect(self.r + gap, self.y, w, self.h)

    def columns(self, n, gap):
        w = (self.w - gap * (n - 1)) / n
        return [Rect(self.x + i * (w + gap), self.y, w, self.h) for i in range(n)]

    def contains(self, p):
        return self.x <= p.x < self.r and self.y <= p.y < self.b


@dataclass
class Hit:
    clicked: bool = False
    held: bool = False
    hovered: bool = False
    right: bool = False
    pressed: bool = False
    released: bool = False


class Kit:
    def __init__(self, image):
        self.image = image             # texture -> ImTextureRef
        self.scale = 1.0
        self._anim, self._drag, self._extents, self._content = {}, {}, {}, {}
        self.dt, self._reset = 1 / 60, None
        fonts = imgui.get_io().fonts
        fonts.clear()
        self.fonts = []
        for path in (T.FONT_REGULAR, T.FONT_BOLD):
            self.fonts.append(fonts.add_font_from_file_ttf(str(path), 16))
            icons = imgui.ImFontConfig()
            icons.merge_mode = True                        # arrows and symbols inside text
            fonts.add_font_from_file_ttf(str(T.FONT_ICONS), 16, icons)
        self.icon_font = fonts.add_font_from_file_ttf(str(T.FONT_ICONS), 16)
        self._style()

    def _style(self):
        s = imgui.get_style()
        s.window_padding = s.item_spacing = s.frame_padding = V2(0, 0)
        s.window_border_size = s.child_border_size = 0
        s.popup_border_size = 1
        s.anti_aliased_lines = s.anti_aliased_fill = True
        c = imgui.Col_

        def put(i, hex_, a=1.0):
            r, g, b = (int(hex_[k:k + 2], 16) / 255 for k in (1, 3, 5))
            s.set_color_(i, imgui.ImVec4(r, g, b, a))
        put(c.window_bg, T.BG)
        put(c.child_bg, T.BG, 0)
        put(c.popup_bg, "#191c21")
        put(c.border, "#343a44")
        put(c.text, T.TEXT)
        put(c.frame_bg, T.RAISED)
        put(c.frame_bg_hovered, T.HOVER)
        put(c.frame_bg_active, T.HOVER)
        put(c.scrollbar_bg, T.BG, 0)
        put(c.scrollbar_grab, "#30353e")
        put(c.scrollbar_grab_hovered, "#414853")
        put(c.scrollbar_grab_active, "#515a67")
        put(c.text_selected_bg, T.ACCENT, 0.35)
        put(c.modal_window_dim_bg, "#000000", 0.6)

    def frame(self, scale):
        """Call once per UI frame, after new_frame()."""
        self.scale, self.dt = scale, imgui.get_io().delta_time
        s = imgui.get_style()
        s.popup_rounding, s.frame_rounding = 10 * scale, 7 * scale
        s.scrollbar_size, s.scrollbar_rounding = 8 * scale, 4 * scale

    # -- basics ---------------------------------------------------------------
    @property
    def dl(self):
        return imgui.get_window_draw_list()

    def px(self, v):
        return v * self.scale

    def anim(self, key, target, rate=14.0):
        v = self._anim.get(key, target)
        if v == target:
            self._anim[key] = v
            return v
        v += (target - v) * (1 - math.exp(-rate * self.dt))
        if -1e-3 < v - target < 1e-3:
            v = target
        self._anim[key] = v
        return v

    def font(self, bold):
        return self.fonts[1 if bold else 0]

    def extent(self, text, size=T.MD, bold=False, wrap=-1.0, font=None):
        """(width, height) of a text, cached: labels hardly ever change."""
        key = (text, self._size(size), bold, round(wrap), font is None)
        out = self._extents.get(key)
        if out is None:
            if len(self._extents) > 4000:
                self._extents.clear()
            imgui.push_font(font or self.font(bold), key[1])
            v = imgui.calc_text_size(text, False, wrap)
            imgui.pop_font()
            out = self._extents[key] = (v.x, v.y)
        return out

    def measure(self, text, size=T.MD, bold=False):
        return self.extent(text, size, bold)[0]

    def _size(self, size):
        return max(9.0, round(size * self.scale))

    def text(self, x, y, text, size=T.MD, color=T.TEXT, bold=False, align=0.0, alpha=1.0, max_w=None):
        """y is the vertical CENTRE of the line. align: 0 left, .5 centre, 1 right."""
        if max_w is not None:
            text = self.fit(text, max_w, size, bold)
        px = self._size(size)
        if align:
            x -= self.measure(text, size, bold) * align
        self.dl.add_text(self.font(bold), px, V2(round(x), round(y - px * 0.5)), rgba(color, alpha), text)

    def fit(self, text, w, size=T.MD, bold=False):
        if self.measure(text, size, bold) <= w:
            return text
        while text and self.measure(text + "…", size, bold) > w:
            text = text[:-1]
        return text.rstrip() + "…"

    def paragraph(self, x, y, w, text, size=T.SM, color=T.DIM, bold=False):
        """Wrapped text from the top-left corner. Returns its height."""
        px = self._size(size)
        self.dl.add_text(self.font(bold), px, V2(round(x), round(y)), rgba(color), text, w)
        return self.extent(text, size, bold, w)[1]

    def icon(self, x, y, name, size=T.MD, color=T.TEXT, alpha=1.0):
        """Centred on (x, y)."""
        px, g = self._size(size), ICONS[name]
        w, h = self.extent(g, size, font=self.icon_font)
        self.dl.add_text(self.icon_font, px, V2(round(x - w / 2), round(y - h / 2)), rgba(color, alpha), g)

    def box(self, r, color, radius=8, alpha=1.0, border=None, border_w=1.0, border_alpha=1.0):
        p0, p1, rr = V2(r.x, r.y), V2(r.r, r.b), self.px(radius)
        if color:
            self.dl.add_rect_filled(p0, p1, rgba(color, alpha), rr)
        if border:
            self.dl.add_rect(p0, p1, rgba(border, border_alpha), rr, self.px(border_w))

    def picture(self, tex, r, radius=6, flip=False, alpha=1.0, tint="#ffffff"):
        """Texture cropped to fill the rect (cover)."""
        tw, th = tex.size
        k = (tw / th) / max(1e-6, r.w / r.h)
        du, dv = (0.5 / k, 0.5) if k > 1 else (0.5, 0.5 * k)
        v0, v1 = (0.5 + dv, 0.5 - dv) if flip else (0.5 - dv, 0.5 + dv)
        self.dl.add_image_rounded(self.image(tex), V2(r.x, r.y), V2(r.r, r.b), V2(0.5 - du, v0), V2(0.5 + du, v1),
                                  rgba(tint, alpha), self.px(radius))

    def contain(self, tex, r, radius=6):
        """The whole picture, letterboxed."""
        a = tex.size[0] / tex.size[1]
        w, h = min(r.w, r.h * a), min(r.h, r.w / a)
        self.picture(tex, Rect(r.cx - w / 2, r.cy - h / 2, w, h), radius, flip=True)

    def hit(self, key, r):
        """Invisible button. Also shows the hand cursor."""
        imgui.set_cursor_screen_pos(V2(r.x, r.y))
        clicked = imgui.invisible_button(key, V2(max(1, r.w), max(1, r.h)))
        h = Hit(clicked, imgui.is_item_active(), imgui.is_item_hovered(), False, imgui.is_item_activated(),
                imgui.is_item_deactivated())
        h.right = h.hovered and imgui.is_mouse_clicked(1)
        if h.hovered:
            imgui.set_mouse_cursor(imgui.MouseCursor_.hand)
        return h

    def tip(self, text, shortcut=None):
        """Tooltip for the last item, after a short rest."""
        if not text or not imgui.is_item_hovered(imgui.HoveredFlags_.delay_normal):
            return
        p = self.px
        imgui.push_style_var(imgui.StyleVar_.window_padding, V2(p(12), p(9)))
        imgui.push_style_var(imgui.StyleVar_.window_rounding, p(8))
        imgui.begin_tooltip()
        imgui.push_font(self.fonts[0], self._size(T.SM))
        imgui.push_text_wrap_pos(p(320))
        imgui.text_unformatted(text)
        if shortcut:
            imgui.push_style_color(imgui.Col_.text, rgba(T.ACCENT))
            imgui.text_unformatted(shortcut)
            imgui.pop_style_color()
        imgui.pop_text_wrap_pos()
        imgui.pop_font()
        imgui.end_tooltip()
        imgui.pop_style_var(2)

    # -- widgets ----------------------------------------------------------------
    def button(self, key, r, label="", icon=None, on=False, color=T.ACCENT, size=T.SM, primary=False, quiet=False,
               radius=8, disabled=False, on_text=T.ON_ACCENT, stacked=False):
        """Filled when `on`. Returns a Hit."""
        h = Hit() if disabled else self.hit(key, r)
        hov, act = self.anim(key + "h", float(h.hovered)), self.anim(key + "o", float(on or primary), 18)
        base = T.PANEL if quiet else T.RAISED
        fill = T.mix(T.mix(base, T.HOVER, hov), color, act)
        if h.held:
            fill = T.mix(fill, "#ffffff" if act > .5 else color, 0.16)
        if not (quiet and hov < .02 and act < .02):
            self.box(r, fill, radius)
        fg = T.mix(T.mix(T.DIM, T.TEXT, max(hov, .55 if not quiet else 0)), on_text, act)
        a = 0.35 if disabled else 1.0
        if icon and not label:
            self.icon(r.cx, r.cy, icon, size + 1, fg, a)
        elif stacked:                                    # icon above a small label
            self.icon(r.cx, r.cy - self.px(11), icon, T.LG, fg, a)
            self.text(r.cx, r.cy + self.px(15), label, T.XS, fg, True, 0.5, a, max_w=r.w - self.px(6))
        elif label:
            pad = self.px(10)
            iw = self.px(size + 9) if icon else 0
            text = self.fit(label, r.w - 2 * pad - iw, size, True)
            tw = self.measure(text, size, True)
            x = r.cx - (tw + iw) / 2
            if icon:
                self.icon(x + self.px(size) / 2, r.cy, icon, size, fg, a)
            self.text(x + iw, r.cy, text, size, fg, True, alpha=a)
        return h

    def switch(self, key, x, y, on, disabled=False):
        """Pill switch, right-aligned at x, centred on y. Returns a Hit."""
        w, hh = self.px(38), self.px(22)
        r = Rect(x - w, y - hh / 2, w, hh)
        h = Hit() if disabled else self.hit(key, r)
        t = self.anim(key, float(on), 16)
        self.box(r, T.mix("#333943", T.ACCENT, t), 11)
        self.dl.add_circle_filled(V2(r.x + hh / 2 + (w - hh) * t, y), hh / 2 - self.px(3),
                                  rgba(T.mix("#aeb5c0", T.ON_ACCENT, t)), 24)
        return h

    def drag_value(self, key, h, value, lo, hi, travel=170, horizontal=False):
        """Relative dragging with fine control on Shift. Returns the new value or None."""
        if h.pressed:
            self._drag[key] = [value, 0.0]
        d = self._drag.get(key)
        if d is None:
            return None
        if not h.held:
            self._drag.pop(key, None)
            return None
        m = imgui.get_io().mouse_delta
        step = (m.x if horizontal else m.x * 0.4 - m.y) / self.px(travel)
        d[1] += abs(m.x) + abs(m.y)
        if step == 0 or d[1] < self.px(3):
            return None
        d[0] += step * (hi - lo) * (0.2 if imgui.get_io().key_shift else 1.0)
        d[0] = min(hi, max(lo, d[0]))
        return d[0]

    def dragged(self, key):
        """How far the active drag went (0 = still a click)."""
        d = self._drag.get(key)
        return d[1] if d else 0.0

    def knob(self, key, r, label, value, lo, hi, text, live=None, ghost=None, default=None):
        """Rotary knob filling the rect, label below. `live`: where the value
        really is after modulation; `ghost`: MIDI position waiting for pick-up.
        Returns (Hit, new value or None)."""
        h = self.hit(key, r)
        new = self.drag_value(key, h, value, lo, hi)
        if h.hovered and not h.held:
            wheel = imgui.get_io().mouse_wheel
            if wheel and imgui.get_io().key_ctrl:
                new = min(hi, max(lo, value + wheel * (hi - lo) * 0.02))
        if h.hovered and imgui.is_mouse_double_clicked(0) and default is not None:
            new = default
            self._drag.pop(key, None)
        rad = min(r.w * 0.5, (r.h - self.px(18)) * 0.5) - self.px(3)
        cx, cy = r.cx, r.y + rad + self.px(3)
        a0, a1 = math.pi * 0.75, math.pi * 2.25
        hov = self.anim(key + "h", float(h.hovered or h.held))

        def at(v):
            return a0 + (a1 - a0) * min(1.0, max(0.0, (v - lo) / (hi - lo)))
        dl, th = self.dl, max(2.0, self.px(3.5))
        dl.add_circle_filled(V2(cx, cy), rad - self.px(5), rgba(T.mix(T.RAISED, T.HOVER, hov)), 40)
        dl.path_arc_to(V2(cx, cy), rad, a0, a1, 40)
        dl.path_stroke(rgba("#2d323b"), th)
        v = at(value)
        if v > a0 + 0.02:
            dl.path_arc_to(V2(cx, cy), rad, a0, v, 40)
            dl.path_stroke(rgba(T.ACCENT), th)
        if live is not None and abs(at(live) - v) > 0.03:
            p = at(live)
            dl.add_circle_filled(V2(cx + math.cos(p) * rad, cy + math.sin(p) * rad), self.px(3.2), rgba(T.TEXT), 16)
        if ghost is not None:
            p = a0 + (a1 - a0) * ghost
            c, s = math.cos(p), math.sin(p)
            dl.add_line(V2(cx + c * (rad - self.px(3)), cy + s * (rad - self.px(3))),
                        V2(cx + c * (rad + self.px(5)), cy + s * (rad + self.px(5))), rgba(T.WARN), self.px(2.5))
        self.text(cx, cy, text, T.SM, T.TEXT, True, 0.5)
        self.text(cx, r.b - self.px(8), label, T.XS, T.mix(T.DIM, T.TEXT, hov), align=0.5, max_w=r.w + self.px(4))
        return h, new

    def slider(self, key, r, value, lo, hi, text="", default=None):
        """Horizontal bar slider. Returns (Hit, new value or None)."""
        h = self.hit(key, r)
        new = None
        if h.hovered and imgui.is_mouse_double_clicked(0) and default is not None:
            new, self._reset = default, key                 # and ignore the rest of this press
        elif not h.held and self._reset == key:
            self._reset = None
        elif h.held and self._reset != key:
            new = lo + (hi - lo) * min(1.0, max(0.0, (imgui.get_io().mouse_pos.x - r.x) / r.w))
        hov = self.anim(key, float(h.hovered or h.held))
        track = Rect(r.x, r.cy - self.px(3), r.w, self.px(6))
        t = min(1.0, max(0.0, (value - lo) / (hi - lo)))
        self.box(track, "#2d323b", 3)
        self.box(Rect(track.x, track.y, max(track.h, track.w * t), track.h), T.ACCENT, 3)
        self.dl.add_circle_filled(V2(r.x + r.w * t, r.cy), self.px(7 + hov), rgba(T.TEXT), 24)
        if text:
            self.text(r.r, r.y - self.px(8), text, T.SM, T.TEXT, True, 1.0)
        return h, new

    def segmented(self, key, r, options, value, size=T.SM):
        """options: [(value, label)]. Returns the clicked value or None."""
        self.box(r, T.RAISED, 8)
        out = None
        for i, ((v, label), c) in enumerate(zip(options, r.inset(self.px(3)).columns(len(options), self.px(2)))):
            h = self.hit(f"{key}{i}", c)
            on = self.anim(f"{key}{i}o", float(v == value), 18)
            hov = self.anim(f"{key}{i}h", float(h.hovered))
            if on > .01 or hov > .01:
                self.box(c, T.mix(T.mix(T.RAISED, "#323843", hov), T.ACCENT, on), 6)
            self.text(c.cx, c.cy, label, size, T.mix(T.mix(T.DIM, T.TEXT, hov), T.ON_ACCENT, on), True, 0.5,
                      max_w=c.w - self.px(4))
            if h.clicked:
                out = v
        return out

    def heading(self, r, text, right=None):
        """Quiet section title on the first line of `r`; removes that line."""
        line = r.cut_top(self.px(16), self.px(8))
        self.text(line.x, line.cy, text, T.XS, T.MUTED, True)
        if right:
            self.text(line.r, line.cy, right, T.XS, T.MUTED, align=1.0)
        return line

    # -- scrolling and popups -----------------------------------------------------
    def begin_scroll(self, key, r):
        """Child window over `r`; returns a tall Rect to lay content out in."""
        imgui.set_cursor_screen_pos(V2(r.x, r.y))
        imgui.begin_child(key, V2(r.w, r.h), 0, imgui.WindowFlags_.no_background)
        p = imgui.get_cursor_screen_pos()
        self._scroll = (key, p.y)
        over = self._content.get(key, 0) > r.h + 1                 # leave room for the scroll bar
        return Rect(p.x, p.y, r.w - (self.px(14) if over else 0), 1e5)

    def end_scroll(self, content_bottom):
        key, top = self._scroll
        self._content[key] = content_bottom - top
        imgui.set_cursor_screen_pos(V2(imgui.get_cursor_screen_pos().x, content_bottom))
        imgui.dummy(V2(1, 1))
        imgui.end_child()

    def begin_popup(self, key, w, x=None, y=None, above=False):
        """Returns a Rect to fill, or None when closed. Pair with end_popup()."""
        if x is not None:
            c = imgui.Cond_
            imgui.set_next_window_pos(V2(x, y), c.always if above else c.appearing, V2(0, 1 if above else 0))
        pad = self.px(8)
        imgui.push_style_var(imgui.StyleVar_.window_padding, V2(pad, pad))
        imgui.set_next_window_size(V2(self.px(w), 0))
        ok = imgui.begin_popup(key, imgui.WindowFlags_.no_scrollbar)
        imgui.pop_style_var()
        if not ok:
            return None
        p = imgui.get_cursor_screen_pos()
        return Rect(p.x, p.y, self.px(w) - 2 * pad, 1e5)

    def end_popup(self, r):
        """`r.y` must be just below the last row."""
        imgui.set_cursor_screen_pos(V2(r.x, r.y))
        imgui.dummy(V2(1, 0.1))
        imgui.end_popup()

    def row(self, key, r, label, icon=None, on=False, note=None, color=T.TEXT, height=38):
        """A menu row cut from the top of `r`."""
        line = r.cut_top(self.px(height), self.px(2))
        h = self.hit(key, line)
        if h.hovered or on:
            self.box(line, T.HOVER, 6, 1.0 if h.hovered else 0.6)
        x = line.x + self.px(12)
        if icon:
            self.icon(x + self.px(7), line.cy, icon, T.SM, T.ACCENT if on else color)
            x += self.px(26)
        nw = self.measure(note, T.XS) + self.px(12) if note else 0
        self.text(x, line.cy, label, T.SM, T.ACCENT if on else color, on, max_w=line.r - x - nw - self.px(10))
        if note:
            self.text(line.r - self.px(10), line.cy, note, T.XS, T.MUTED, align=1.0)
        return h
