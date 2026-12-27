// Shows a frame of the beat-repeat buffer; every repeat steps a little closer.
#include "fx/common.glsl"
uniform sampler2D u_hold;
uniform float u_zoom, u_mix;
void main() {
    vec2 u = .5 + (v_uv - .5) * (1. - u_zoom);
    vec3 h = textureLod(u_hold, u, 0.).rgb;
    o = vec4(mix(S(v_uv), h, u_mix), 1.);
}
