#include "scenes/monoliths_light.glsl"
in vec3 in_pos;
out vec3 v_n, v_pos;
void main() {
    v_n = in_pos; v_pos = u_orb + in_pos * (.34 + .05 * u_kick + .12 * buildup);
    gl_Position = g_viewproj * vec4(v_pos, 1.);
}
