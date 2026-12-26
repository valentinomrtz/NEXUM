// Both pictures fold into the same spinning kaleidoscope, swap there, and unfold.
#include "transitions/common.glsl"
vec2 fold(vec2 p, float n, float spin) {
    float w = TAU / n, a = abs(mod(atan(p.y, p.x) + spin, w) - w * .5);
    return length(p) * vec2(cos(a), sin(a));
}
void main() {
    vec2 p = toP(v_uv);
    float s = u_t * u_t * (3. - 2. * u_t) * 3.4, r = length(p);
    float open_ = smoothstep(.0, .42, u_t) * smoothstep(1., .58, u_t) * 1.5;
    float m = 1. - smoothstep(open_ - .30, open_, r + .02);
    vec2 q = rot(s * .5) * fold(p, 8., s) * mix(1., .72, bell(u_t));
    float w = smoothstep(.44, .56, u_t + (r - .5) * -.10 * bell(u_t));
    q += vec2(.10, .16) * bell(u_t);
    vec3 k = mix(A(toUV(q)), B(toUV(q)), w);
    vec3 base = u_t < .5 ? A(v_uv) : B(v_uv);
    float ring = exp(-abs(r - open_ + .15) * 26.) * bell(u_t) * step(.001, open_);
    o = vec4(mix(base, k, m) + palCycle(r + flow * .1) * ring * .8, 1.);
}
