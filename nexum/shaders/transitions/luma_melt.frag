// A burns away from its shadows to its highlights while it sags; B is underneath.
#include "transitions/common.glsl"
void main() {
    float n = noise(vec3(toP(v_uv) * vec2(9., 2.2), u_seed)) * .5 + noise(vec2(v_uv.x * u_aspect * 40., u_seed)) * .22;
    vec2 u = v_uv + vec2(0., u_t * u_t * (.30 + .45 * n));
    vec3 a = A(u), b = B(v_uv + vec2(0., (1. - u_t) * (1. - u_t) * -.06));
    float l = luma(a), key = sat(l / (l + .35)) * .62 + .38 * (.5 + n), t = u_t * 1.32 - .16;
    float w = smoothstep(key - .16, key + .16, t);
    float edge = pow(bell(w), 3.) * bell(u_t) * (.12 + sat(l));
    o = vec4(mix(a, b, w) + palCycle(key + flow * .1) * edge * 1.6, 1.);
}
