#include "scenes/foundry_common.glsl"
out vec3 v_pos;
void main() {
    vec2 q = vec2[6](vec2(-1,-1), vec2(1,-1), vec2(1,1), vec2(-1,-1), vec2(1,1), vec2(-1,1))[gl_VertexID];
#ifdef FLOOR
    v_pos = vec3(q.x * 16., 0., q.y * 24. - 12.);
    gl_Position = g_viewproj * vec4(v_pos, 1.);
#else
    v_pos = vec3(q * vec2(32., 16.) + vec2(0., 10.), -26.);
    gl_Position = project(v_pos);
#endif
}
