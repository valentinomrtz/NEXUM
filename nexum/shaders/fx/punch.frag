// Camera punch: zoom + radial blur that hits with the kick.
#include "fx/common.glsl"
void main() {
    float k = u_amt * (.14 + .86 * kick);
    vec2 d = v_uv - .5;
    float j = dither(gl_FragCoord.xy), w = 0.;
    vec3 c = vec3(0.);
    const int N = 16;
    for (int i = 0; i < N; i++) {
        float t = (float(i) + j) / float(N), a = 1.15 - t;
        c += S(.5 + d * (1. - k * (.12 + .30 * t))) * a;
        w += a;
    }
    o = vec4(c / w * (1. + .35 * k), 1.);
}
