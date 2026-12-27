// Film burn: a leak of light sweeps over, both pictures overexpose inside it and B is what remains.
#include "transitions/common.glsl"
void main() {
    vec2 p = toP(v_uv);
    float n = noise(vec3(p * 1.1, u_seed + flow * .3)) * .7 + noise(vec3(p * 2.7, u_seed + 5.)) * .25;
    float k = bell(u_t), x = p.x / u_aspect * .9 + n * .5, c0 = mix(-1.05, 1.05, u_t);
    float leak = exp(-pow((x - c0) * 3.3, 2.)) * k;
    float w = smoothstep(-.06, .06, c0 - x);
    w = mix(w, step(.5, u_t), step(k, 1e-5));
    vec3 c = mix(A(v_uv), B(v_uv), w);
    vec3 tint = mix(g_pal[1].rgb, mix(g_pal[2].rgb, g_pal[3].rgb, .5 + n), leak) + g_pal[4].rgb * pow(leak, 6.) * .7;
    o = vec4(c * (1. + 2.6 * leak * leak) + tint * leak * leak * 1.7, 1.);
}
