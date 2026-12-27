// Film dissolve: highlights of both pictures lead, so the middle never goes grey.
#include "transitions/common.glsl"
void main() {
    vec3 a = A(v_uv), b = B(v_uv);
    float w = sat(u_t + bell(u_t) * .35 * (luma(b) - luma(a)) / (luma(a) + luma(b) + .05));
    o = vec4(mix(a, b, w), 1.);
}
