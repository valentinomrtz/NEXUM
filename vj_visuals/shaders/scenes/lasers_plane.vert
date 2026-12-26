#include "scenes/lasers_common.glsl"
uniform float u_kind;
out vec3 v_pos;
void main() {
    vec2 q = vec2[6](vec2(-1,-1), vec2(1,-1), vec2(1,1), vec2(-1,-1), vec2(1,1), vec2(-1,1))[gl_VertexID];
    v_pos = u_kind < .5 ? vec3(q.x * 40., 0., -30. + q.y * 45.) : vec3(q.x * 60., 20. + q.y * 40., -41.);
    gl_Position = u_kind < .5 ? g_viewproj * vec4(v_pos, 1.) : project(v_pos);
}
