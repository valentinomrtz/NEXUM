#include "scenes/bloom_common.glsl"
in vec3 in_pos; out vec3 v_n, v_pos; out float v_d;
void main() {
    vec3 vo = voronoi(in_pos * 6.);
    v_d = vo.x;
    v_n = in_pos; v_pos = in_pos * vec3(.27, .20, .27) * (1. + .10 * bass + .10 * (1. - vo.x)) + vec3(0., .20, 0.);
    gl_Position = g_viewproj * vec4(v_pos, 1.);
}
