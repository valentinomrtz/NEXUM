"""Dear ImGui on moderngl + GLFW. Works in framebuffer pixels, no PyOpenGL."""
import ctypes
import logging

import glfw
import moderngl
import numpy as np
from imgui_bundle import imgui

log = logging.getLogger("vj.ui")
_VERT = """#version 410 core
uniform vec2 u_size; in vec2 in_pos; in vec2 in_uv; in vec4 in_col; out vec2 uv; out vec4 col;
void main() { uv = in_uv; col = in_col; gl_Position = vec4(in_pos.x / u_size.x * 2. - 1., 1. - in_pos.y / u_size.y * 2., 0., 1.); }
"""
_FRAG = """#version 410 core
uniform sampler2D u_tex; in vec2 uv; in vec4 col; out vec4 o; void main() { o = col * texture(u_tex, uv); }
"""


def _keymap():
    k, m = imgui.Key, {}
    names = {"LEFT": "left_arrow", "RIGHT": "right_arrow", "UP": "up_arrow", "DOWN": "down_arrow",
             "LEFT_CONTROL": "left_ctrl", "RIGHT_CONTROL": "right_ctrl", "KP_ENTER": "keypad_enter"}
    for n in ("TAB BACKSPACE ENTER ESCAPE INSERT DELETE SPACE PAGE_UP PAGE_DOWN HOME END LEFT RIGHT UP DOWN "
              "LEFT_CONTROL RIGHT_CONTROL LEFT_SHIFT RIGHT_SHIFT LEFT_ALT RIGHT_ALT KP_ENTER "
              "A C V X Y Z").split():
        m[getattr(glfw, "KEY_" + n)] = getattr(k, names.get(n, n.lower()))
    return m


class ImguiBackend:
    """Owns the ImGui context of one window. Feed it GLFW events, call begin()/end()."""

    def __init__(self, ctx, window):
        self.ctx, self.window = ctx, window
        self.imctx = imgui.create_context()
        io = imgui.get_io()
        io.set_ini_filename("")
        io.set_log_filename("")
        io.config_error_recovery_enable_assert = False
        io.config_error_recovery_enable_tooltip = False
        io.config_error_recovery_enable_debug_log = True
        io.backend_flags |= imgui.BackendFlags_.renderer_has_textures
        size = ctx.info.get("GL_MAX_TEXTURE_SIZE", 4096)
        pio = imgui.get_platform_io()
        pio.renderer_texture_max_width = pio.renderer_texture_max_height = min(size, 4096)
        self.prog = ctx.program(vertex_shader=_VERT, fragment_shader=_FRAG)
        self.vbo = self.ibo = self.vao = None
        self._textures, self._own = {}, {}
        self._keys = _keymap()
        self._t = glfw.get_time()

    # -- input ---------------------------------------------------------------
    def _ratio(self):
        ww, _ = glfw.get_window_size(self.window)
        fw, _ = glfw.get_framebuffer_size(self.window)
        return fw / ww if ww else 1.0

    def on_mouse_pos(self, x, y):
        r = self._ratio()
        imgui.get_io().add_mouse_pos_event(x * r, y * r)

    def on_mouse_leave(self):
        imgui.get_io().add_mouse_pos_event(-1e6, -1e6)

    def on_mouse_button(self, button, down):
        if button < 3:
            imgui.get_io().add_mouse_button_event(button, bool(down))

    def on_scroll(self, dx, dy):
        imgui.get_io().add_mouse_wheel_event(dx, dy)

    def on_char(self, char):
        imgui.get_io().add_input_character(char)

    def on_key(self, key, down, mods):
        io = imgui.get_io()
        for bit, m in ((glfw.MOD_CONTROL, imgui.Key.mod_ctrl), (glfw.MOD_SHIFT, imgui.Key.mod_shift),
                       (glfw.MOD_ALT, imgui.Key.mod_alt)):
            io.add_key_event(m, bool(mods & bit))
        if key in self._keys:
            io.add_key_event(self._keys[key], bool(down))

    # -- textures ------------------------------------------------------------
    def image(self, tex):
        """Register a moderngl texture for this frame -> ImTextureRef."""
        self._textures[tex.glo] = tex
        return imgui.ImTextureRef(tex.glo)

    def _sync_font_textures(self):
        st = imgui.ImTextureStatus
        for t in imgui.get_platform_io().textures:
            if t.status == st.want_create:
                px = np.asarray(t.get_pixels_array(), "u1")
                tex = self.ctx.texture((t.width, t.height), 4, px.tobytes())
                tex.repeat_x = tex.repeat_y = False
                self._own[tex.glo] = tex
                t.set_tex_id(tex.glo)
                t.status = st.ok
            elif t.status == st.want_updates:
                px = np.asarray(t.get_pixels_array(), "u1").reshape(t.height, t.width, 4)
                for r in t.updates:
                    self._own[t.tex_id].write(px[r.y:r.y + r.h, r.x:r.x + r.w].tobytes(), viewport=(r.x, r.y, r.w, r.h))
                t.status = st.ok
            elif t.status == st.want_destroy:
                old = self._own.pop(t.tex_id, None)
                if old:
                    old.release()
                t.set_tex_id(0)
                t.status = st.destroyed

    # -- frame ---------------------------------------------------------------
    def begin(self):
        io = imgui.get_io()
        io.display_size = imgui.ImVec2(*glfw.get_framebuffer_size(self.window))
        now = glfw.get_time()
        io.delta_time = min(0.25, max(1e-4, now - self._t))
        self._t = now
        self._textures.clear()
        imgui.new_frame()

    def abort(self):
        """Recover after an exception in the middle of a frame."""
        try:
            imgui.end_frame()
        except Exception:
            log.exception("imgui could not recover")

    def end(self, clear=(0.0, 0.0, 0.0)):
        imgui.render()
        self._sync_font_textures()
        data = imgui.get_draw_data()
        w, h = (int(v) for v in imgui.get_io().display_size)
        ctx = self.ctx
        scr = ctx.screen
        scr.use()
        scr.viewport = ctx.viewport = (0, 0, w, h)
        ctx.scissor = None
        if clear is not None:
            scr.clear(*clear)
        vs, ix, cmds, vo, io_ = [], [], [], 0, 0
        for cl in data.cmd_lists:
            nv, ni = cl.vtx_buffer.size(), cl.idx_buffer.size()
            if not ni:
                continue
            vs.append((ctypes.c_char * (nv * imgui.VERTEX_SIZE)).from_address(cl.vtx_buffer.data_address()))
            raw = (ctypes.c_char * (ni * imgui.INDEX_SIZE)).from_address(cl.idx_buffer.data_address())
            ix.append(np.frombuffer(raw, "u4" if imgui.INDEX_SIZE == 4 else "u2").astype("u4") + vo)
            cmds += [(c, io_) for c in cl.cmd_buffer if c.elem_count]
            vo, io_ = vo + nv, io_ + ni
        if not cmds:
            return
        self._upload(b"".join(bytes(v) for v in vs), np.concatenate(ix).tobytes())
        ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        self.prog["u_size"].value = (w, h)
        bound = None
        for c, base in cmds:
            x0, y0, x1, y1 = c.clip_rect
            x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(w, int(x1 + .5)), min(h, int(y1 + .5))
            if x1 <= x0 or y1 <= y0:
                continue
            tid = c.tex_ref.get_tex_id()
            if tid != bound:
                t = self._own.get(tid) or self._textures.get(tid)
                if t is None:
                    continue
                t.use(0)
                bound = tid
            ctx.scissor = (x0, h - y1, x1 - x0, y1 - y0)
            self.vao.render(moderngl.TRIANGLES, vertices=c.elem_count, first=base + c.idx_offset)
        ctx.scissor = None
        ctx.disable(moderngl.BLEND)

    def _upload(self, v, i):
        if self.vbo is None or self.vbo.size < len(v) or self.ibo.size < len(i):
            self.vbo = self.ctx.buffer(reserve=max(1 << 18, len(v) * 2), dynamic=True)
            self.ibo = self.ctx.buffer(reserve=max(1 << 17, len(i) * 2), dynamic=True)
            self.vao = self.ctx.vertex_array(self.prog, [(self.vbo, "2f 2f 4f1", "in_pos", "in_uv", "in_col")],
                                             index_buffer=self.ibo, index_element_size=4)
        self.vbo.orphan()
        self.ibo.orphan()
        self.vbo.write(v)
        self.ibo.write(i)

    def close(self):
        imgui.destroy_context(self.imctx)
