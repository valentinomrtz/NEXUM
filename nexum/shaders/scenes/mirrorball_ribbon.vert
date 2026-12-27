// Liquid ribbons: closed Lissajous loops round the ball with a travelling, syncopated ripple.
#include "scenes/mirrorball_common.glsl"
in vec3 in_pos; in float in_k;
out vec3 v_pos, v_n; out vec2 v_uv; flat out float v_k;
vec3 loop_(float t, float k) {
    float a = t * TAU, ph = flow * (.16 + .05 * k) * (k == 1. ? -1. : 1.);
    float r = 3.9 + .5 * k + .35 * sin(a * 3. + flow * .4 + k) + .9 * u_burst.x - .35 * u_burst.z;
    vec3 p = vec3(r * cos(a + ph), (.7 + .28 * k) * sin(a * 2. + ph * 1.7 + k * 2.1) + .22 * sin(a * 5. - flow * .9 + k), r * sin(a + ph));
    p.y += .16 * sin(a * 9. - flow * 2.2) * (.4 + .6 * bass);
    p.yz = rot(.35 * sin(k * 2.4 + 1.)) * p.yz; p.xy = rot(.4 * cos(k * 1.9)) * p.xy;
    return p + u_hero.xyz;
}
vec3 surf(vec2 q, float k) {
    vec3 c = loop_(q.x, k), T = normalize(loop_(q.x + .002, k) - c), O = normalize(c - u_hero.xyz);
    vec3 B = normalize(cross(T, O)); O = cross(B, T);
    float tw = q.x * TAU * (1. + k) + flow * .25 + .5 * sin(q.x * TAU * 4. + flow), v = q.y * 2. - 1.;
    float w = (.08 + .24 * u_amt.z) * (1. + .55 * sin(q.x * TAU * 6. - flow * 1.4 + k * 2.) + .25 * hist(.1, fract(q.x + k * .3)));
    vec3 W = cos(tw) * B + sin(tw) * O, U = cross(W, T);
    return c + W * v * w + U * (.16 * w * cos(v * 3.6));                 // gutter section: catches long highlights
}
void main() {
    vec2 q = in_pos.xy; const float e = .0012;
    v_pos = surf(q, in_k); v_uv = q; v_k = in_k;
    v_n = normalize(cross(surf(q + vec2(e, 0.), in_k) - v_pos, surf(q + vec2(0., .02), in_k) - v_pos));
    gl_Position = project(v_pos);
}
