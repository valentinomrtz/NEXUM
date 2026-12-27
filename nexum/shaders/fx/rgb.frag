// Spectral split: a smooth dispersion rather than three copies. Radial + a slow turning direction, wider on kicks.
#include "fx/common.glsl"
void main() {
    vec2 p = toP(v_uv);
    float a = flow * .35;
    vec2 d = (p * .065 + vec2(cos(a), sin(a) * .5) * .016) * u_amt * (.55 + .75 * kick + .3 * snare);
    vec3 c = vec3(0.), w = vec3(0.);
    float j = dither(gl_FragCoord.xy) - .5;
    const int N = 12;
    for (int i = 0; i < N; i++) {
        float t = (float(i) + .5 + j) / float(N);
        vec3 k = max(1. - abs(t * 2. - vec3(.25, 1., 1.75)) * vec3(1.6, 1.8, 1.6), 0.);
        c += S(toUV(p + d * (t - .5) * 2.)) * k; w += k;
    }
    o = vec4(c / w, 1.);
}
