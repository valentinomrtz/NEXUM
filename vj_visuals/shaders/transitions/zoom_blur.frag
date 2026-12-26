// Fly into A, come out in B: one continuous accelerating camera move.
#include "transitions/common.glsl"
void main() {
    vec2 d = v_uv - .5;
    float k = bell(u_t), za = exp2(-2.6 * u_t * u_t), zb = exp2(1.5 * (1. - u_t) * (1. - u_t));
    float mixv = smoothstep(.36, .64, u_t), j = dither(gl_FragCoord.xy), w = 0.;
    vec3 c = vec3(0.);
    const int N = 16;
    for (int i = 0; i < N; i++) {
        float t = (float(i) + j) / float(N), s = 1. - .42 * k * k * t, g = 1.2 - t;
        vec3 x = mixv < 1. ? A(.5 + d * za * s) : vec3(0.), y = mixv > 0. ? B(.5 + d * zb * s) : vec3(0.);
        c += mix(x, y, mixv) * g; w += g;
    }
    o = vec4(c / w * (1. + .5 * k * k), 1.);
}
