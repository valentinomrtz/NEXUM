#include "scenes/corridor_common.glsl"
in vec3 in_pos, in_normal; in vec2 in_uv; in vec4 in_inst;
out vec3 v_p, v_n, v_l; out vec2 v_id; out float v_seg;
void main() {
    vec3 p = in_pos, n = in_normal;
    if (in_uv.y >= 1.) {
        mat2 m = rot(u_spin * (mod(in_inst.y, 24.) < 12. ? 1. : -1.));
        p.xy = p.xy * m; n.xy = n.xy * m;
    }
    p.x *= in_inst.z; n.x *= in_inst.z;
    v_l = p; v_id = in_uv; v_seg = in_inst.y;
    p.z -= in_inst.x;
    v_p = p; v_n = n;
    gl_Position = g_viewproj * vec4(bend(p), 1.);
}
