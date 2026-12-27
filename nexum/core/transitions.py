"""Scene-to-scene transitions. Every one is exactly A at t = 0 and exactly B at
t = 1, eased, HDR in and out."""
import moderngl

# name: (shader, ease exponent). 1 = linear progress, for the ones that do their own timing.
_DEFS = {
    "Crossfade": ("crossfade", 2),
    "Luma melt": ("luma_melt", 1),
    "Zoom blur": ("zoom_blur", 1),
    "Glitch cut": ("glitch_cut", 1),
    "Iris": ("iris", 1.25),
    "Liquid": ("liquid", 1),
    "Kaleido spin": ("kaleido_spin", 1),
    "Particles": ("particles", 1),
    "Light burn": ("light_burn", 1),
    "Shutter": ("shutter", 1),
    "Tile flip": ("tiles", 1),
    "Cube": ("cube", 2),
    "Ink bleed": ("ink", 1),
}


def _ease(t, p):
    """Symmetric ease in/out; p = 1 is linear."""
    return 0.5 * (2 * t) ** p if t < 0.5 else 1 - 0.5 * (2 - 2 * t) ** p


class Transitions:
    NAMES = tuple(_DEFS)

    def __init__(self, gfx):
        self.gfx = gfx
        self._pass = {n: gfx.fullscreen(f"transitions/{f}.frag") for n, (f, _) in _DEFS.items()}
        self._points = gfx.program("transitions/particles.vert", "transitions/particles_point.frag")
        self._copy = gfx.fullscreen("post/copy.frag")
        self._seed, self._last = 1.0, (None, 1.0)

    def render(self, name, tex_a, tex_b, t, target, audio):
        """Draw the mix of tex_a and tex_b at t (0..1) into target."""
        if t <= 0.0 or t >= 1.0:
            self._copy.tex(u_src=tex_a if t <= 0.0 else tex_b).run(target)
            return
        name = name if name in _DEFS else "Crossfade"
        if name != self._last[0] or t < self._last[1]:      # a new one starts: vary it
            self._seed = (self._seed * 1.6180339 + 5.31) % 61.0
        self._last = (name, t)
        w, h = target.size
        u = dict(u_t=_ease(t, _DEFS[name][1]), u_aspect=w / h, u_seed=self._seed)
        if name == "Particles":
            rows = 100
            u["u_grid"] = (float(round(rows * w / h)), float(rows))
        self._pass[name].tex(u_a=tex_a, u_b=tex_b).run(target, **u)
        if name == "Particles":
            self._points.tex(u_a=tex_a).set(u_height=float(h), **u)
            self.gfx.state(depth=False, blend="premul")
            self.gfx.points(self._points, int(u["u_grid"][0] * rows))
            self.gfx.ctx.disable(moderngl.BLEND)
