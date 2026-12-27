#include "scenes/ferrofluid_atlas.glsl"
uniform sampler2D u_spikes;   // row 0: dir, height; row 1: angular width, tip radius
uniform int u_face;
flat out vec4 v_s; flat out vec2 v_w; out vec3 v_d;
void main() {
    v_s = texelFetch(u_spikes, ivec2(gl_InstanceID, 0), 0);
    v_w = texelFetch(u_spikes, ivec2(gl_InstanceID, 1), 0).xy;
    float sg = u_face < 3 ? 1. : -1.; int k = u_face % 3;
    vec3 n = FN[k] * sg, u = FN[(k + 1) % 3], v = FN[(k + 2) % 3];
    vec3 t = normalize(cross(v_s.xyz, abs(v_s.y) < .9 ? vec3(0, 1, 0) : vec3(1, 0, 0))), b = cross(v_s.xyz, t);
    vec2 q = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2. - 1.;
    v_d = v_s.xyz + (t * q.x + b * q.y) * tan(min(v_w.x, 1.2)) * step(1e-3, v_s.w);
    gl_Position = vec4(dot(v_d, u) / GUTTER, dot(v_d, v) / GUTTER, 0., dot(v_d, n));
}
