#include "scenes/ferrofluid_surface.glsl"
#define FLOOR_Y -1.32
in vec3 in_pos;
in vec4 i_ball;      // centre, radius
in vec4 i_shape;     // stretch axis * amount, spikiness
uniform float u_mirror;
centroid out vec3 v_dir, v_pos; flat out vec4 v_shape;
void main() {
    vec3 d = normalize(in_pos);
    // pull vertices uphill so needle tips are always well sampled
    vec4 s = surf(d, i_shape.w);
    d = normalize(d + s.xyz * .012);
    s = surf(d, i_shape.w);
    vec3 p = d * s.w;
    float st = length(i_shape.xyz);
    if (st > 1e-4) { vec3 a = i_shape.xyz / st; float l = dot(p, a); p = (p - a * l) / sqrt(1. + st) + a * l * (1. + st); }
    v_pos = i_ball.xyz + p * i_ball.w;
    v_dir = d; v_shape = i_shape;
    vec3 q = v_pos;
    if (u_mirror > .5) q.y = 2. * FLOOR_Y - q.y;
    gl_Position = g_viewproj * vec4(q, 1.);
}
