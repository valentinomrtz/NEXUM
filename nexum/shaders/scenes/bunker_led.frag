#include "scenes/bunker_common.glsl"
in vec3 v_pos, v_n, v_obj; in vec2 v_uv; in vec4 v_i; out vec4 o;
uniform float u_flip, u_kind;
void main() {
    if (u_flip < 0. && v_pos.y < FLOOR) discard;
    vec3 cam = g_cam_pos.xyz; if (u_flip < 0.) cam.y = 2. * FLOOR - cam.y;
    float d = length(v_pos - cam);
    vec3 col = u_kind < .5 ? ledColor(v_i.x) : mix(g_pal[4].rgb, g_pal[3].rgb, .35 * u_tint);
    o = vec4(col * (v_i.y * 9. + .02) * exp(-max(d - 10., 0.) * .02), 1.);
}
