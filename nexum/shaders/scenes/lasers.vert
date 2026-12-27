#include "scenes/lasers_common.glsl"
in vec3 in_pos, in_normal; in vec2 in_uv; in vec4 in_i;
uniform mat4 u_model;
out vec3 v_pos, v_n; out vec2 v_uv; flat out float v_k;
void main() {
    vec4 p = u_model * vec4(in_pos + in_i.xyz, 1.);
    v_pos = p.xyz; v_n = mat3(u_model) * in_normal; v_uv = in_uv; v_k = in_i.w;
    gl_Position = project(v_pos);
}
