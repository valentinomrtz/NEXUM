// Mirrored wedges, opening like an iris from the centre. The number of wedges
// cross-fades in time (never between two counts at rest).
#include "fx/common.glsl"
uniform float u_na, u_nb, u_nmix;
vec3 wedge(vec2 p, float n) {
    float w = TAU / n, a = atan(p.y, p.x) + flow * .07;
    a = abs(mod(a, w) - w * .5);
    float s = a + flow * .11;                                  // what the wedge looks at turns too
    vec2 q = length(p) * vec2(cos(s), sin(s)) * (1.12 - .12 * kick * u_amt);
    return S(toUV(q + vec2(.30 * sin(flow * .17), .20 * cos(flow * .13))));
}
void main() {
    vec2 p = toP(v_uv);
    float r = length(p), open_ = ease(u_amt / .3) * 1.35;
    vec3 k = wedge(p, u_na);
    if (u_nmix > 0.) k = mix(k, wedge(p, u_nb), u_nmix);
    o = vec4(mix(S(v_uv), k, 1. - smoothstep(open_ - .32, open_, r)), 1.);
}
