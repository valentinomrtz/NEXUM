#include "scenes/cymatics_common.glsl"
in vec3 in_pos, in_normal; in vec2 in_uv;
out vec3 v_p, v_n; out float v_rim, v_ang;
void main() {
    vec3 p = in_pos;
    float r = length(p.xz);
    v_rim = smoothstep(.998, 1.002, r);
    v_ang = in_uv.y;
    v_n = in_normal;
    p.y += plateY(plate(p.xz)) * (1. - smoothstep(.97, 1., r));
    v_p = p;
    gl_Position = g_viewproj * vec4(p, 1.);
}
