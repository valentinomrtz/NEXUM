#include "common/noise.glsl"
#include "scenes/reactor_common.glsl"
in vec3 in_pos;
uniform mat4 u_model;
out vec3 v_lp, v_pos;
void main() {
    v_lp = in_pos;
    float swell = 1. + .05 * u_kick + .12 * u_open + .035 * noise(in_pos * 3. + flow * 1.2) * (1. + 2. * bass);
    v_pos = (u_model * vec4(in_pos * CORE_R * swell, 1.)).xyz;
    gl_Position = g_viewproj * vec4(v_pos, 1.);
}
