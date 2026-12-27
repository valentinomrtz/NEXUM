#include "scenes/medusa_body.glsl"
in vec2 in_uv;
uniform float u_shell;
out vec3 v_pos, v_n, v_loc; out vec2 v_uv;
void main() {
    float th = in_uv.x * TAU, v = in_uv.y * .997 + .003;
    vec3 o; mat3 B; body(flow, u_phase, o, B);
    vec3 p = bell(th, v, u_phase, u_shell);
    vec3 du = bell(th + .01, v, u_phase, u_shell) - bell(th - .01, v, u_phase, u_shell);
    vec3 dv = bell(th, v + .006, u_phase, u_shell) - bell(th, v - .002, u_phase, u_shell);
    v_n = B * normalize(cross(dv, du));
    v_loc = p; v_uv = vec2(th, v);
    v_pos = o + B * p * u_place.w;
    gl_Position = g_viewproj * vec4(v_pos, 1.);
}
