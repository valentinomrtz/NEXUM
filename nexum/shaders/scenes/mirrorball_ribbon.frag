#include "scenes/mirrorball_common.glsl"
#include "common/pbr.glsl"
#include "scenes/mirrorball_club.glsl"
in vec3 v_pos, v_n; in vec2 v_uv; flat in float v_k; out vec4 o;
void main() {
    if (u_flip < 0. && v_pos.y < 0.) discard;
    vec3 N = normalize(v_n), V = normalize(eye() - v_pos); if (dot(N, V) < 0.) N = -N;
    vec3 base = palCycle(v_k * .27 + .12 + .12 * sin(v_uv.x * TAU * 2. + flow * .3));
    float F = .10 + .90 * fresnel(N, V, 4.);
    vec3 c = base * base * (envDiffuse(N) * .6 + .04) + club(reflect(-V, N), 0.) * mix(base, vec3(1.), .45) * (F + .12) * 1.9;
    c += base * pow(1. - sat(dot(N, V)), 3.) * .35;
    c += mirrorLight(v_pos, 1.6) * base * .8;
    float rim = smoothstep(.93, 1., abs(v_uv.y * 2. - 1.)); c += mix(base, g_pal[4].rgb, .4) * rim * (.6 + 1.6 * u_burst.w);
    o = vec4(c, 1.);
}
