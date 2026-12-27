#include "scenes/serpent_common.glsl"
in vec3 in_pos; out vec3 v_l, v_n, v_pos;
void main() {
    float s = float(gl_InstanceID) * 2. - 1.;
    v_l = vec3(in_pos.x * s, in_pos.yz);
    vec3 p = vec3(s * .150, .100, .402) + vec3(in_pos.x, in_pos.y, in_pos.z) * .058;
    v_pos = (u_head * vec4(p, 1.)).xyz; v_n = normalize(mat3(u_head) * in_pos);
    EMIT(v_pos);
}
