#include "scenes/skull_common.glsl"
in vec3 in_pos; out vec3 v_n, v_p; out float v_h;
void main() {
    float h = fbm(in_pos * 2.2 + flow * .6, 4);
    vec3 p = in_pos * (.30 + .10 * u_out + .16 * h * (.5 + bass)) * vec3(1., .95, 1.1) + vec3(0., .16, -.08);
    p = (u_head * vec4(p, 1.)).xyz;
    v_n = mat3(u_head) * in_pos; v_h = h; v_p = p;
    gl_Position = g_viewproj * vec4(p, 1.);
}
