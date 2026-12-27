#include "scenes/medusa_body.glsl"
in vec3 in_pos, in_normal;
out vec3 v_pos, v_n; out float v_h;
void main() {
    vec3 o; mat3 B; body(flow, u_phase, o, B);
    float c = squeeze(u_phase - .05) * u_pulse;
    vec3 k = vec3(1. - .16 * c, 1. + .16 * c, 1. - .16 * c) * (1. + .06 * bass);
    v_n = B * normalize(in_normal / k); v_h = in_pos.y;
    v_pos = o + B * (in_pos * k + in_normal * .012 * noise(in_pos * 9. + flow * .3)) * u_place.w;
    gl_Position = g_viewproj * vec4(v_pos, 1.);
}
