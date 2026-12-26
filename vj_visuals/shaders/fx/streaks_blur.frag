// One stage of the anamorphic streak: 7 horizontal taps, each stage 4x wider than the last.
#include "fx/common.glsl"
uniform float u_stride, u_first;
void main() {
    float px = u_stride / float(textureSize(u_src, 0).x), w = 0.;
    vec3 c = vec3(0.);
    for (int i = -3; i <= 3; i++) {
        float a = exp(-abs(float(i)) * .32);
        vec2 u = v_uv + vec2(float(i) * px, 0.);
        vec3 s = clean(textureLod(u_src, u, 0.).rgb);
        if (u_first > .5) {                                    // only what outshines its surroundings above and below
            vec3 n = max(textureLod(u_src, u + vec2(0., .022), 0.).rgb, textureLod(u_src, u - vec2(0., .022), 0.).rgb);
            s *= smoothstep(.5, 1.8, max(s.r, max(s.g, s.b))) * smoothstep(.05, .8, 1. - luma(n) / (luma(s) + .01));
            s /= 1. + luma(s) * .06;
        }
        c += s * a; w += a;
    }
    o = vec4(c / w, 1.);
}
