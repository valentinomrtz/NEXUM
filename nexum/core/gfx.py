"""Thin convenience layer over moderngl: shader loading with #include, a
tolerant uniform setter, render targets, and the per-frame Globals block."""
import re
from pathlib import Path

import moderngl
import numpy as np

SHADER_DIR = Path(__file__).resolve().parent.parent / "shaders"
_INCLUDE = re.compile(r'^\s*#include\s+"([^"]+)"\s*$', re.M)

# Texture units reserved by the engine; scenes use 0..11.
UNIT_ENV, UNIT_HISTORY, UNIT_AUDIO = 13, 14, 15


def _load(path, seen):
    if path in seen:
        return ""
    seen.add(path)
    text = (SHADER_DIR / path).read_text(encoding="utf-8")
    return _INCLUDE.sub(lambda m: _load(m.group(1), seen), text)


def shader_source(path_or_source, defines=None):
    """Expand a shader file (relative to shaders/) or raw GLSL source, with
    the version line, defines and the Globals block always prepended."""
    seen = set()
    head = "#version 410 core\n"
    head += "".join(f"#define {k} {v}\n" for k, v in (defines or {}).items())
    head += _load("common/globals.glsl", seen)
    if "\n" in path_or_source:
        body = _INCLUDE.sub(lambda m: _load(m.group(1), seen), path_or_source)
    else:
        body = _load(path_or_source, seen)
    return head + body


class Shader:
    """A program whose uniforms can be set even if the GLSL compiler
    optimised them away, and which accepts numpy matrices directly."""

    def __init__(self, gfx, program):
        self.gfx, self.program = gfx, program
        self._u = {n: program[n] for n in program}
        if "Globals" in self._u:
            self._u["Globals"].binding = 0
        for name, unit in (("u_env", UNIT_ENV), ("u_history", UNIT_HISTORY), ("u_audio", UNIT_AUDIO)):
            if name in self._u:
                self._u[name].value = unit

    def set(self, **uniforms):
        for name, v in uniforms.items():
            u = self._u.get(name)
            if u is None:
                continue
            if isinstance(v, np.ndarray):
                v = v.astype("f4")
                u.write((v.T if v.ndim == 2 and v.shape[0] == v.shape[1] else v).tobytes("C"))
            else:
                u.value = v
        return self

    def tex(self, **textures):
        """Bind textures to sampler uniforms: sh.tex(u_a=t0, u_b=t1).
        Units are assigned 0,1,2... in argument order for this call, so pass
        every texture a draw needs in ONE call."""
        for unit, (name, t) in enumerate(textures.items()):
            t = getattr(t, "tex", t)
            if name in self._u:
                t.use(unit)
                self._u[name].value = unit
        return self


class Pass:
    """A full-screen fragment pass. `run(target, uniforms...)`."""

    def __init__(self, gfx, frag, defines=None):
        self.shader = gfx.program("common/fullscreen.vert", frag, defines=defines)
        self.vao = gfx.ctx.vertex_array(self.shader.program, [])
        self.gfx = gfx

    def set(self, **u):
        self.shader.set(**u)
        return self

    def tex(self, **t):
        self.shader.tex(**t)
        return self

    def run(self, target, **uniforms):
        """Draw into `target` (Target or fbo). Depth test and blending are off."""
        self.shader.set(**uniforms)
        fbo = getattr(target, "fbo", target)
        fbo.use()
        self.gfx.ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE | moderngl.BLEND)
        self.vao.render(moderngl.TRIANGLES, vertices=3)


class Target:
    """Framebuffer + its textures. `.tex` is attachment 0, `.texs` all."""

    def __init__(self, gfx, size, comps=4, dtype="f2", count=1, depth=False, samples=0, wrap=False):
        ctx = gfx.ctx
        self.size = (max(1, int(size[0])), max(1, int(size[1])))
        self.samples = samples
        if samples:
            self.texs = [ctx.renderbuffer(self.size, comps, samples=samples, dtype=dtype) for _ in range(count)]
            self.depth = ctx.depth_renderbuffer(self.size, samples=samples) if depth else None
        else:
            self.texs = [ctx.texture(self.size, comps, dtype=dtype) for _ in range(count)]
            for t in self.texs:
                t.filter = (moderngl.LINEAR, moderngl.LINEAR)
                t.repeat_x = t.repeat_y = wrap
            self.depth = ctx.depth_texture(self.size) if depth else None
            if self.depth:
                self.depth.compare_func = ""
                self.depth.filter = (moderngl.NEAREST, moderngl.NEAREST)
                self.depth.repeat_x = self.depth.repeat_y = False
        self.fbo = ctx.framebuffer(self.texs, self.depth)

    @property
    def tex(self):
        return self.texs[0]

    def use(self):
        self.fbo.use()

    def clear(self, r=0.0, g=0.0, b=0.0, a=1.0):
        self.fbo.clear(r, g, b, a, depth=1.0)

    def release(self):
        self.fbo.release()
        for t in self.texs:
            t.release()
        if self.depth:
            self.depth.release()


class PingPong:
    """Two targets for feedback effects and GPU simulations.
    Read `.src`, draw into `.dst`, then `.swap()`."""

    def __init__(self, gfx, size, **kw):
        self.src, self.dst = Target(gfx, size, **kw), Target(gfx, size, **kw)

    def swap(self):
        self.src, self.dst = self.dst, self.src

    def clear(self, *rgba):
        self.src.clear(*rgba)
        self.dst.clear(*rgba)

    def release(self):
        self.src.release()
        self.dst.release()


class ShadowMap:
    """Directional-light depth map. Sample with common/shadow.glsl."""

    def __init__(self, gfx, size=2048):
        ctx = gfx.ctx
        self.gfx, self.size = gfx, size
        self.tex = ctx.depth_texture((size, size))
        self.tex.compare_func = "<="
        self.tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self.tex.repeat_x = self.tex.repeat_y = False
        self.fbo = ctx.framebuffer(depth_attachment=self.tex)
        self.matrix = np.eye(4)

    def begin(self, light_dir, center=(0, 0, 0), radius=6.0):
        """Point the light and start drawing casters. `light_dir` points from
        the scene TOWARDS the light. Returns the light view-projection."""
        from .mathx import look_at, normalize, ortho
        d = normalize(light_dir)
        c = np.asarray(center, dtype=float)
        up = (0, 0, 1) if abs(d[1]) > 0.95 else (0, 1, 0)
        self.matrix = ortho(radius, radius, 0.1, radius * 4) @ look_at(c + d * radius * 2, c, up)
        self.fbo.use()
        self.fbo.clear(depth=1.0)
        self.gfx.ctx.enable(moderngl.DEPTH_TEST)
        return self.matrix

    def release(self):
        self.fbo.release()
        self.tex.release()


class GpuMesh:
    """Indexed mesh (position, normal, uv) + optional per-instance buffer.

    Vertex attributes are named in_pos (vec3), in_normal (vec3), in_uv (vec2);
    instance attributes are whatever `inst_format`/`inst_attrs` say."""

    def __init__(self, gfx, mesh, instances=None, inst_format=None, inst_attrs=()):
        ctx = gfx.ctx
        self.gfx, self.count = gfx, len(mesh.indices)
        inter = np.concatenate([mesh.positions, mesh.normals, mesh.uvs], axis=1).astype("f4")
        self.vbo = ctx.buffer(inter.tobytes())
        self.ibo = ctx.buffer(mesh.indices.astype("u4").tobytes())
        self.inst = self.inst_fmt = None
        self.inst_attrs = tuple(inst_attrs)
        self.instances = 1
        if instances is not None:
            inst = np.asarray(instances, "f4")
            self.instances = len(inst)
            self.inst = ctx.buffer(inst.tobytes(), dynamic=True)
            self.inst_fmt = inst_format + "/i"
        self._vaos = {}

    def update_instances(self, data):
        data = np.asarray(data, "f4")
        self.instances = len(data)
        self.inst.orphan(max(self.inst.size, data.nbytes))
        self.inst.write(data.tobytes())

    def _vao(self, shader):
        key = id(shader)
        if key not in self._vaos:
            prog = shader.program
            fmt, names = [], []
            for name, f, n in (("in_pos", "3f", 12), ("in_normal", "3f", 12), ("in_uv", "2f", 8)):
                if name in prog:
                    fmt.append(f)
                    names.append(name)
                else:
                    fmt.append(f"{n}x")
            content = [(self.vbo, " ".join(fmt), *names)] if names else []
            if self.inst is not None:
                parts = self.inst_fmt[:-2].split()
                f2, n2 = [], []
                for part, name in zip(parts, self.inst_attrs):
                    if name in prog:
                        f2.append(part)
                        n2.append(name)
                    else:
                        f2.append(f"{int(part[:-1] or 1) * 4}x")
                if n2:
                    content.append((self.inst, " ".join(f2) + "/i", *n2))
            self._vaos[key] = self.gfx.ctx.vertex_array(prog, content, index_buffer=self.ibo, index_element_size=4)
        return self._vaos[key]

    def draw(self, shader, instances=None, mode=moderngl.TRIANGLES):
        n = self.instances if instances is None else instances
        if n > 0:
            self._vao(shader).render(mode, instances=n)

    def release(self):
        for v in self._vaos.values():
            v.release()
        for b in (self.vbo, self.ibo, self.inst):
            if b is not None:
                b.release()


class Gfx:
    """Factory for GPU resources, handed to every scene as `self.gfx`."""

    def __init__(self, ctx):
        self.ctx = ctx
        ctx.gc_mode = "context_gc"   # free GL objects dropped by Python, safely, in ctx.gc()
        ctx.enable(moderngl.PROGRAM_POINT_SIZE)
        self._programs = {}
        self.max_samples = min(4, ctx.info["GL_MAX_SAMPLES"] if "GL_MAX_SAMPLES" in ctx.info else 4)

    def collect(self):
        """Free GL objects Python has dropped. (ctx.gc() trips over objects
        that were also released explicitly.)"""
        while self.ctx.objects:
            obj = self.ctx.objects.popleft()
            if hasattr(obj, "release"):
                obj.release()

    def program(self, vert, frag=None, geom=None, tcs=None, tes=None, varyings=(), defines=None):
        """Compile (and cache) a program from files under shaders/ or source."""
        key = (vert, frag, geom, tcs, tes, tuple(varyings), tuple(sorted((defines or {}).items())))
        if key not in self._programs:
            def src(s):
                return shader_source(s, defines) if s else None
            try:
                prog = self.ctx.program(
                    vertex_shader=src(vert), fragment_shader=src(frag), geometry_shader=src(geom),
                    tess_control_shader=src(tcs), tess_evaluation_shader=src(tes), varyings=varyings)
            except Exception as exc:
                raise RuntimeError(f"Shader error in {vert if chr(10) not in vert else '<src>'} + "
                                   f"{frag if frag and chr(10) not in frag else '<src>'}:\n{exc}") from None
            self._programs[key] = Shader(self, prog)
        return self._programs[key]

    def fullscreen(self, frag, defines=None):
        return Pass(self, frag, defines)

    def target(self, size, **kw):
        return Target(self, size, **kw)

    def pingpong(self, size, **kw):
        return PingPong(self, size, **kw)

    def shadow_map(self, size=2048):
        return ShadowMap(self, size)

    def mesh(self, mesh, **kw):
        return GpuMesh(self, mesh, **kw)

    def data_texture(self, array, linear=False, wrap=False):
        """float32 texture from an (H,W) or (H,W,C) array."""
        a = np.asarray(array, "f4")
        comps = 1 if a.ndim == 2 else a.shape[2]
        t = self.ctx.texture((a.shape[1], a.shape[0]), comps, a.tobytes(), dtype="f4")
        f = moderngl.LINEAR if linear else moderngl.NEAREST
        t.filter = (f, f)
        t.repeat_x = t.repeat_y = wrap
        return t

    def points(self, shader, n, mode=moderngl.POINTS):
        """Attribute-less draw of n vertices (use gl_VertexID)."""
        key = ("points", id(shader))
        if key not in self._programs:
            self._programs[key] = self.ctx.vertex_array(shader.program, [])
        self._programs[key].render(mode, vertices=n)

    def instanced(self, shader, vertices, instances, mode=moderngl.TRIANGLES):
        """Attribute-less instanced draw (gl_VertexID / gl_InstanceID)."""
        key = ("points", id(shader))
        if key not in self._programs:
            self._programs[key] = self.ctx.vertex_array(shader.program, [])
        self._programs[key].render(mode, vertices=vertices, instances=instances)

    # Common GL states, so scenes don't sprinkle raw flags around.
    def state(self, depth=True, cull=False, blend=None, depth_write=True):
        """blend: None | 'alpha' | 'add' | 'premul'."""
        c = self.ctx
        c.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE | moderngl.BLEND)
        if depth:
            c.enable(moderngl.DEPTH_TEST)
        if cull:
            c.enable(moderngl.CULL_FACE)
        if blend:
            c.enable(moderngl.BLEND)
            c.blend_func = {
                "alpha": (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA, moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA),
                "add": (moderngl.ONE, moderngl.ONE),
                "premul": (moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA),
            }[blend]
        self.depth_mask(depth_write)

    def depth_mask(self, on):
        fbo = self.ctx.fbo
        if fbo is not None:
            fbo.depth_mask = bool(on)
