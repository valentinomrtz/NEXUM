#include "scenes/skull_common.glsl"
out vec2 v_uv;
void main() {
    vec2 q = vec2[6](vec2(-1,-1), vec2(1,-1), vec2(1,1), vec2(-1,-1), vec2(1,1), vec2(-1,1))[gl_VertexID];
    vec3 e = vec3((float(gl_InstanceID) * 2. - 1.) * EYE.x, EYE.yz);
    vec3 p = (u_head * vec4(e, 1.)).xyz;
    p.x += sliceShift(floor(sliceBand(p.y)));
    vec3 x = vec3(g_view[0].x, g_view[1].x, g_view[2].x), y = vec3(g_view[0].y, g_view[1].y, g_view[2].y);
    v_uv = q;
    gl_Position = g_viewproj * vec4(p + (x * q.x + y * q.y) * (.16 + .03 * kick), 1.);
}
