#include "common/noise.glsl"
#include "scenes/reactor_common.glsl"
in vec2 v_uv; out vec4 o;
uniform sampler2D u_mask; uniform vec2 u_center; uniform float u_rays;
void main() {
    vec2 d = (u_center - v_uv) * .92; float j = dither(gl_FragCoord.xy), w = 1.;
    vec3 s = vec3(0.), tint = hotColor();
    for (int i = 0; i < 28; i++) {
        float t = (float(i) + j) / 28.;
        s += tint * min(luma(textureLod(u_mask, v_uv + d * t, 0.).rgb), 5.) * exp(-(1. - t) * 1.6);
    }
    vec2 q = (v_uv - u_center) * vec2(g_res.x * g_res.w, 1.);
    o = vec4(s / 28. * u_rays * 1.9 / (1. + .9 * u_open) * exp(-dot(q, q) * 1.2), 0.);
}
