// A wave of liquid crosses the picture; behind it is B.
#include "transitions/common.glsl"
void main() {
    vec2 p = toP(v_uv);
    float n = noise(vec3(p * 1.7, u_seed + flow * .2)) * .55 + noise(vec3(p * 4.3 + 9., flow * .3)) * .20;
    float x = dot(p, normalize(vec2(1., .45))) / 1.12 + n * .42;         // about -1.1 .. 1.1
    float f = mix(-1.38, 1.38, u_t) - x;                                 // > 0 : the wave has passed
    float e = exp(-f * f * 14.);
    vec2 g = vec2(noise(vec3(p * 3.1, flow * .25 + 3.)), noise(vec3(p * 3.1 + 20., flow * .25))) * 1.4 + vec2(-1., -.45) * f * 1.6;
    vec2 d = g * e * .20 * smoothstep(0., .1, u_t) * smoothstep(1., .9, u_t);
    float w = smoothstep(-.07, .07, f);
    vec3 a = vec3(A(v_uv + d * .9).r, A(v_uv + d).g, A(v_uv + d * 1.12).b);
    vec3 b = vec3(B(v_uv - d * .9).r, B(v_uv - d).g, B(v_uv - d * 1.12).b);
    vec3 N = normalize(vec3(g * e * 1.7, 1.));
    float s = pow(max(dot(N, normalize(vec3(.4, .55, .7))), 0.), 36.) * e;
    o = vec4(mix(a, b, w) + (g_pal[4].rgb * s * 1.6 + palCycle(n + .4) * e * e * .35) * bell(u_t), 1.);
}
