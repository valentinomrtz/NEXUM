// Top view of the grains: rgb = light they shed on the plate, a = contact shadow
#include "scenes/cymatics_common.glsl"
#include "scenes/cymatics_look.glsl"
uniform sampler2D u_pos;
uniform int u_side;
flat out vec4 v_col;
void main() {
    ivec2 id = ivec2(gl_VertexID % u_side, gl_VertexID / u_side);
    vec4 P = texelFetch(u_pos, id, 0);
    float h = max(P.y - plateY(plate(P.xz)), 0.), k = 1. / (1. + h * 6.);
    gl_Position = vec4(P.xz, 0., 1.);
    gl_PointSize = 1. + min(h * 30., 3.);
    v_col = vec4(grainColor(P.xyz, P.w, float(gl_VertexID)) * k, k) / (gl_PointSize * gl_PointSize);
}
