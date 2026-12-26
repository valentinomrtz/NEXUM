#include "scenes/mirrorball_common.glsl"
#include "common/pbr.glsl"
#include "scenes/mirrorball_club.glsl"
in vec3 v_pos, v_n; in vec2 v_uv; flat in vec4 v_t; out vec4 o;
void main() {
    if (u_flip < 0. && v_pos.y < 0.) discard;
    vec3 N = normalize(v_n), V = normalize(eye() - v_pos);
    if (v_t.z < -.5 || (v_t.z > -.1 && v_t.z < .1)) {       // back and sides: dark glass, lit by the core
        vec3 c = envLight(N, V, vec3(.12), .9, .35, .5);
        c += palCycle(v_t.x * .6 + .2) * u_burst.x * .9 * (1. + kick);
        o = vec4(c, 1.); return;
    }
    vec3 R = reflect(-V, N);
    vec3 c = club(R, v_t.x) * mix(vec3(.86), pal(v_t.y) * .5 + .5, .18) * mix(.75, 1.1, v_t.x) * 1.25;
    c = c * (.35 + .65 * smoothstep(-1., .4, N.y + .5)) + .02;
    // Off-beat hats set a random handful of tiles off.
    float pick = step(.93, hash12(v_t.xy * 91.7 + floor(g_beat.z + .5)));
    c += mix(g_pal[4].rgb, palCycle(v_t.y), .35) * pick * u_burst.w * u_burst.w * 5. * (.4 + u_wave.w);
    c *= 1. + u_burst.z * .8;
    o = vec4(min(c, vec3(30.)), 1.);
}
