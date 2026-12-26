"""The preview's settings panel: audio source, sensitivity, visuals, performance."""
import math
from pathlib import Path

from imgui_bundle import imgui

from .audio.capture import Meters
from .core.palette import PALETTES
from .ui.backend import ImguiBackend

FONT = Path(__file__).parent / "assets" / "fonts" / "Roboto-Regular.ttf"
ACCENT, OK, BAD, DIM = (0.45, 0.36, 1.0, 1), (0.25, 0.9, 0.55, 1), (1.0, 0.42, 0.35, 1), (0.62, 0.62, 0.72, 1)
RES = {"1280x720": (1280, 720), "1600x900": (1600, 900), "1920x1080": (1920, 1080)}
_STATUS = (("Listening:", "Escuchando:"), (" - silent", " (en silencio)"), ("(output)", ""), ("(input)", "(entrada)"),
           ("Searching for audio...", "Buscando música..."), ("Audio error:", "Error de audio:"),
           ("No audio device found, waiting for one...", "No hay ningún dispositivo de sonido"),
           ("Waiting for", "Esperando a"), ("to be connected...", ""), ("retrying...", "reintentando..."),
           ("locked by another program (ASIO or exclusive mode)", "bloqueado por otro programa (ASIO o modo exclusivo)"))


def spanish(status):
    for a, b in _STATUS:
        status = status.replace(a, b)
    return status


def _vec(c):
    return imgui.ImVec4(*c)


class Panel:
    def __init__(self, ctx, win, scale):
        self.ui = ImguiBackend(ctx, win)
        self.visible, self.meters, self.k = True, None, scale
        imgui.get_io().fonts.add_font_from_file_ttf(str(FONT), round(17 * scale))
        st = imgui.get_style()
        st.scale_all_sizes(scale)
        st.window_rounding, st.frame_rounding, st.grab_rounding = 10 * scale, 6 * scale, 6 * scale
        st.window_padding, st.item_spacing = imgui.ImVec2(18 * scale, 16 * scale), imgui.ImVec2(8 * scale, 8 * scale)
        C = imgui.Col_
        for key, col in {C.window_bg: (0.055, 0.055, 0.085, 0.93), C.border: (1, 1, 1, 0.07),
                         C.frame_bg: (1, 1, 1, 0.07), C.frame_bg_hovered: (1, 1, 1, 0.12),
                         C.frame_bg_active: (1, 1, 1, 0.16), C.slider_grab: ACCENT, C.slider_grab_active: ACCENT,
                         C.check_mark: ACCENT, C.button: (1, 1, 1, 0.08), C.button_hovered: (1, 1, 1, 0.16),
                         C.button_active: ACCENT, C.header: (*ACCENT[:3], 0.35), C.header_hovered: (1, 1, 1, 0.1),
                         C.header_active: ACCENT, C.popup_bg: (0.08, 0.08, 0.12, 0.98),
                         C.plot_histogram: ACCENT, C.separator: (1, 1, 1, 0.08)}.items():
            st.set_color_(key, _vec(col))

    def close(self):
        if self.meters:
            self.meters.close()
        self.ui.close()

    # -- widgets ---------------------------------------------------------------
    def _title(self, text):
        imgui.dummy(imgui.ImVec2(0, 4 * self.k))
        imgui.text_colored(_vec(DIM), text)
        imgui.separator()

    def _bar(self, v, w, col=ACCENT, h=8):
        p, d, h = imgui.get_cursor_screen_pos(), imgui.get_window_draw_list(), h * self.k
        y = p.y + (imgui.get_frame_height() - h) / 2
        r = h / 2
        u32 = lambda c: imgui.color_convert_float4_to_u32(_vec(c))
        d.add_rect_filled(imgui.ImVec2(p.x, y), imgui.ImVec2(p.x + w, y + h), u32((1, 1, 1, 0.09)), r)
        v = max(0.0, min(1.0, v))
        if v > 0.01:
            d.add_rect_filled(imgui.ImVec2(p.x, y), imgui.ImVec2(p.x + max(h, w * v), y + h), u32(col), r)
        imgui.dummy(imgui.ImVec2(w, imgui.get_frame_height()))

    def _percent(self, label, value, top, level=None):
        w = imgui.get_content_region_avail().x
        imgui.align_text_to_frame_padding()
        imgui.text(label)
        imgui.same_line(98 * self.k)
        imgui.set_next_item_width(w - (98 + (90 if level is not None else 0)) * self.k)
        _, new = imgui.slider_float(f"##{label}", value * 100, 0, top * 100, "%.0f %%")
        if imgui.is_item_hovered() and imgui.is_mouse_double_clicked(0):
            new = 100.0
        if level is not None:
            imgui.same_line()
            self._bar(level, imgui.get_content_region_avail().x)
        return new / 100

    # -- panel -------------------------------------------------------------------
    def draw(self, app):
        if self.visible and self.meters is None:
            self.meters = Meters()
        elif not self.visible and self.meters is not None:
            self.meters.close()
            self.meters = None
        if not self.visible:
            return
        self.ui.begin()
        try:
            self._window(app)
        except Exception:
            self.ui.abort()
            raise
        self.ui.end(clear=None)

    def _window(self, app):
        io, k = imgui.get_io(), self.k
        imgui.set_next_window_pos(imgui.ImVec2(16 * k, 16 * k))
        imgui.set_next_window_size(imgui.ImVec2(min(440 * k, io.display_size.x - 32 * k), io.display_size.y - 32 * k))
        F = imgui.WindowFlags_
        imgui.begin("panel", None, F.no_title_bar | F.no_resize | F.no_move | F.no_collapse)
        self._audio(app)
        self._tone(app)
        self._visual(app)
        self._speed(app)
        imgui.dummy(imgui.ImVec2(0, 4 * k))
        imgui.text_colored(_vec(DIM), "Tab: ocultar este panel   F: pantalla completa   M: otro monitor")
        imgui.end()

    def _audio(self, app):
        f, wide = app.frame, imgui.get_content_region_avail().x
        self._title("FUENTE DE AUDIO")
        imgui.push_text_wrap_pos(0)
        imgui.text_colored(_vec(OK if f.signal else BAD),
                           ("" if f.signal else "Sin señal. ") + (spanish(app.audio.status) if not app.demo else "Pista de prueba"))
        if not f.signal and not app.demo:
            imgui.text_disabled("Pon música en este PC. Si usas un programa de DJ, su salida debe ser WASAPI compartido, no ASIO.")
        imgui.pop_text_wrap_pos()
        if imgui.radio_button("Automático (busca dónde suena)", app.source is None and not app.demo):
            app.set_source(None)
        items = self.meters.items if self.meters else []
        if self.meters and not self.meters.ready:
            imgui.text_disabled("Buscando dispositivos...")
        if self.meters and self.meters.error:
            imgui.text_colored(_vec(BAD), self.meters.error)
        for kind, title in (("output", "Lo que suena por..."), ("input", "Entradas y micrófonos")):
            group = [(s, v) for s, v in items if s.kind == kind]
            if not group:
                continue
            if kind == "input":
                if not imgui.collapsing_header(title):
                    continue
            else:
                imgui.text_disabled(title)
            for s, rms in group:
                name = s.name + ("  (predeterminado)" if s.is_default and kind == "output" else "")
                meter = 80 * k if (k := self.k) and kind == "output" else 0
                while imgui.calc_text_size(name).x > wide - meter - 44 * k and len(name) > 8:
                    name = name[:-4].rstrip(" .") + "..."
                if imgui.radio_button(f"{name}##{s.id}", app.source == s.id and not app.demo):
                    app.set_source(s.id)
                if imgui.is_item_hovered():
                    imgui.set_tooltip(s.name)
                if meter:
                    imgui.same_line(wide - meter + imgui.get_style().window_padding.x)
                    if rms is None:
                        imgui.text_colored(_vec(BAD), "ocupado" if self.meters.problem(s) else "...")
                    else:
                        self._bar((20 * math.log10(max(rms, 1e-6)) + 60) / 55, meter, OK)
        if imgui.radio_button("Pista de prueba (sin sonido)", app.demo):
            app.demo = True

    def _tone(self, app):
        t, f = app.tone, app.frame
        self._title("SENSIBILIDAD")
        t.overall = self._percent("General", t.overall, 3, f.level)
        t.bass = self._percent("Graves", t.bass, 3, max(f.bass, f.kick))
        t.mid = self._percent("Medios", t.mid, 3, max(f.mid, f.snare))
        t.high = self._percent("Agudos", t.high, 3, max(f.high, f.hat))
        if imgui.button("Restablecer"):
            t.overall = t.bass = t.mid = t.high = 1.0
        imgui.same_line()
        imgui.text_disabled(f"{f.bpm:.0f} BPM")

    def _visual(self, app):
        e = app.engine
        self._title("VISUAL")
        w = (imgui.get_content_region_avail().x - 16 * self.k) / 3
        for i, n in enumerate(app.names):
            on = e.current is not None and e.current.name == n
            if on:
                imgui.push_style_color(imgui.Col_.button, _vec(ACCENT))
            if imgui.button(f"{e.instances[n].label if n in e.instances else n}##{n}", imgui.ImVec2(w, 32 * self.k)):
                app.go(i, 0.6)
            if on:
                imgui.pop_style_color()
            if i % 3 < 2 and i < len(app.names) - 1:
                imgui.same_line()
        _, app.auto = imgui.checkbox("Cambiar solo con la música", app.auto)
        imgui.set_next_item_width(-1)
        if imgui.begin_combo("##pal", f"Colores: {e.palette_name}"):
            for p in PALETTES:
                if imgui.selectable(p, p == e.palette_name)[0]:
                    e.set_palette(p)
            imgui.end_combo()
        e.speed = self._percent("Velocidad", e.speed, 2.5)
        _, on = imgui.checkbox("Modo proyector", bool(e.settings.projector))
        e.settings.projector = float(on)

    def _speed(self, app):
        self._title("RENDIMIENTO")
        good = app.fps > 57
        imgui.text_colored(_vec(OK if good else BAD), f"{app.fps:.0f} fps")
        imgui.same_line()
        imgui.text_disabled(f"gráfica {app.gpu_ms:.1f} ms, detalle {app.engine.quality:.0%}")
        imgui.push_text_wrap_pos(0)
        imgui.text_disabled(app.gpu_name)
        imgui.pop_text_wrap_pos()
        cur = "{}x{}".format(*app.engine.size)
        imgui.set_next_item_width(-1)
        if imgui.begin_combo("##res", f"Resolución: {cur}"):
            for name, size in RES.items():
                if imgui.selectable(name, name == cur)[0]:
                    app.set_resolution(size)
            imgui.end_combo()
