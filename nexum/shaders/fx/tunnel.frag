// Endless zoom: portals of the picture inside the picture, spiralling towards the room. No feedback, so it stays sharp.
#include "fx/common.glsl"
void main() {
    float ratio = mix(2.2, 1.6, u_amt), ph = fract(flow * .22), twist = .26 * u_amt;
    vec3 c = vec3(0.);
    float left = 1.;
    vec2 p = toP(v_uv);
    for (int i = 7; i >= 0 && left > .004; i--) {              // smallest (front) to largest (back)
        float k = ph + 2. - float(i), s = pow(ratio, k);
        vec2 q = rot(-twist * k) * p / s;
        float d = length(q) - .46;                             // round portal
        float a = i == 0 ? 1. : smoothstep(.006, -.006, d);
        a *= smoothstep(-5., -3.6, k);                         // born out of the vanishing point
        vec3 rim = mix(palCycle(k * .17 + flow * .05), g_pal[4].rgb, exp(-abs(d) * 260.) * .5);
        vec3 l = S(toUV(q * 1.05)) * mix(1., .45 + .55 * smoothstep(.0, -.30, d), u_amt)
               + rim * (exp(-abs(d) * 110.) * (1.4 + 2. * kick) + exp(min(d, 0.) * 26.) * .12) * u_amt;
        c += left * a * l;
        left *= 1. - a;
    }
    o = vec4(mix(S(v_uv), c, ease(u_amt / .22)), 1.);
}
