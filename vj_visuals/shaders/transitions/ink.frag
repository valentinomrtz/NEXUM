// Drops of ink fall on A and bleed through the paper until everything is B.
#include "transitions/common.glsl"
void main() {
    vec2 p = toP(v_uv);
    vec2 q = p + .16 * vec2(noise(vec3(p * 2.6, u_seed)), noise(vec3(p * 2.6 + 40., u_seed)));
    float fib = fbm(vec3(q * 6.5, u_seed * 1.7), 4), d = 9.;
    for (int i = 0; i < 9; i++) {
        vec2 h = hash21(float(i) * 7.3 + u_seed), c = (h - .5) * vec2(u_aspect, 1.) * 1.05;
        if (i == 0) c *= .25;
        float born = i == 0 ? 0. : .10 + .40 * hash11(float(i) + u_seed);
        float r = max(u_t - born, 0.);
        d = min(d, length(q - c) - (pow(r, .85) * .92 - .02) * (.75 + .5 * h.x));
    }
    float f = -d + fib * .30 * bell(u_t);
    f = mix(f, 1., smoothstep(.62, 1., u_t)) - (1. - smoothstep(0., .06, u_t));
    float w = smoothstep(-.015, .03, f), k = smoothstep(0., .06, u_t) * smoothstep(1., .85, u_t);
    float edge = exp(-abs(f - .01) * 48.) * k, wet = exp(-max(f, 0.) * 9.) * w * k;
    vec3 a = A(v_uv + normalize(p + 1e-4) * .02 * exp(-max(-f, 0.) * 14.) * k), b = B(v_uv + fib * wet * .10);
    b *= mix(1., .45, wet * .8);
    o = vec4(mix(a, b, w) + palCycle(.35 + fib * .5) * edge * (1.5 + fib * 2.), 1.);
}
