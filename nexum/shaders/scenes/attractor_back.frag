#include "common/noise.glsl"
in vec2 v_uv; out vec4 o;
void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    vec2 q = (v_uv - .5) * vec2(g_res.x / g_res.y, 1.);
    float d = length(q * vec2(.7, 1.)), n = fbm(rd * 2.2 + vec3(flow * .03, 0., 0.), 3);
    vec3 c = g_pal[0].rgb * 1.2 + mix(g_pal[1].rgb, g_pal[3].rgb, sat(.5 + .6 * q.x + n)) * .10 * exp(-d * d * 4.) * (1. + .5 * bass + drop);
    o = vec4(max(c * (.75 + .9 * n), 0.), 1.);
}
