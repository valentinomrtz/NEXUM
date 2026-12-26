// LED wall / halftone: round emitters whose size follows the light. Big enough to read from the back of the room.
#include "fx/common.glsl"
void main() {
    float cell = mix(7., 24., u_amt) * PX;
    vec2 p = toP(v_uv) / cell, id = floor(p) + .5, f = p - id;
    vec2 q = id * cell, e = vec2(.25, -.25) * cell;
    vec3 c = (S(toUV(q + e.xx)) + S(toUV(q + e.xy)) + S(toUV(q + e.yx)) + S(toUV(q + e.yy))) * .25;
    float m = max(c.r, max(c.g, c.b)), v = pow(sat(m / (.55 + m) * 1.25), .7);
    float r = .09 + .35 * v, aa = .9 / float(textureSize(u_src, 0).y) / cell;
    float d = length(f), dot_ = 1. - smoothstep(r - aa, r + aa, d);
    vec3 lit = c * (1.25 + .9 * (1. - smoothstep(0., r, d))) * min(.55 / (r * r * 3.1416 + .12), 2.2);
    vec3 led = lit * dot_ + c * .045;
    o = vec4(mix(S(v_uv), led, ease(u_amt / .2)), 1.);
}
