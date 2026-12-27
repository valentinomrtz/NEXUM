#include "common/noise.glsl"
in vec2 v_uv; out vec4 o;
void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    vec2 q = (v_uv - vec2(.5, .62)) * vec2(g_res.x / g_res.y, 1.);
    float d = length(q);
    vec3 c = g_pal[0].rgb * 1.2 + mix(g_pal[1].rgb, g_pal[2].rgb, sat(q.x + .5)) * .16 * exp(-d * d * 2.2) * (.7 + .5 * energy + .8 * drop);
    c *= .75 + .5 * noise(vec3(rd * 2.5 + vec3(0., flow * .03, 0.)));
    o = vec4(max(c, 0.), 1.);
}
