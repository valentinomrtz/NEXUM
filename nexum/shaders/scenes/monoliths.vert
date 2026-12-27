#include "scenes/monoliths_common.glsl"
in vec3 in_pos, in_normal; in vec2 in_cell;
uniform mat4 u_vp;
out vec3 v_pos, v_n, v_l; flat out vec4 v_look; flat out vec2 v_cell; flat out float v_top;
void main() {
    ivec2 c = ivec2(in_cell);
    vec4 st = texelFetch(u_state, c, 0); v_look = texelFetch(u_look, c, 0);
    mat2 m = rot(-st.z); float fit = .94 / (abs(m[0][0]) + abs(m[0][1]));
    vec2 q = m * (in_pos.xz * fit * PITCH);
    // Bevels keep their size: the top half rides on the height, the bottom half stays below the floor
    float y = in_pos.y > 0. ? st.x + (in_pos.y - .5) * PITCH + dot(v_look.xy, q) : -1.6;
    vec2 centre = cellPos(in_cell);
    v_pos = vec3(centre.x + q.x, y, centre.y + q.y);
    vec3 n = vec3(m * in_normal.xz, in_normal.y).xzy;
    n.xz -= v_look.xy * max(n.y, 0.);
    v_n = n; v_l = in_pos; v_cell = in_cell; v_top = st.x;
#ifdef DEPTH
    gl_Position = u_vp * vec4(v_pos, 1.);
#else
    gl_Position = g_viewproj * vec4(v_pos, 1.);
#endif
}
