// Posterised contour bands with solarised (folded) highlights, slowly drifting through the tones.
#include "fx/common.glsl"
void main() {
    vec3 c = S(v_uv), lab = toLab(c);
    float n = mix(11., 5., u_amt), x = lab.x * n - flow * .12, i = floor(x), f = x - i;
    float aa = clamp(fwidth(lab.x * n), .02, .5);
    float L = (i + smoothstep(1. - aa, 1., f) + .55 + flow * .12) / n;
    L = mix(lab.x, L, ease(u_amt * 1.6));
    float turn = mix(1.15, .64, u_amt);                        // tones above this turn back on themselves
    L = L > turn ? mix(.30, turn, exp(-(L - turn) * 3.2)) : L;
    vec2 ab = mix(lab.yz * (1. + .6 * u_amt), toLab(palCycle(i / n * 1.3 + flow * .03)).yz, .8 * ease(u_amt * 1.2 - .1));
    vec3 r = fromLab(vec3(max(L, 0.), ab));
    r *= 1. - .45 * u_amt * (1. - smoothstep(0., 2.5 * aa, min(f, 1. - f)));   // inked contour
    o = vec4(mix(c, r, ease(u_amt / .15)), 1.);
}
