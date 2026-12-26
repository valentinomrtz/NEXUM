"""Transitions placeholder: replaced by the full set."""

_FRAG = """
in vec2 v_uv; out vec4 o; uniform sampler2D u_a, u_b; uniform float u_t;
void main() { o = mix(textureLod(u_a, v_uv, 0.), textureLod(u_b, v_uv, 0.), smoothstep(0., 1., u_t)); }
"""


class Transitions:
    NAMES = ("Crossfade",)

    def __init__(self, gfx):
        self._p = gfx.fullscreen(_FRAG)

    def render(self, name, tex_a, tex_b, t, target, audio):
        self._p.tex(u_a=tex_a, u_b=tex_b).run(target, u_t=t)
