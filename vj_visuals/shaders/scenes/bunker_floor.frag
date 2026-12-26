// u_kind 0: wet concrete floor, blended over the mirrored world. 1: the light panel at the far end.
#include "scenes/bunker_common.glsl"
in vec3 v_pos; out vec4 o;
uniform float u_kind, u_flip;
void main() {
    if (u_kind > .5) {
        if (u_flip < 0. && v_pos.y < FLOOR) discard;
        o = vec4(backColor() * u_back * (3.5 + 2.5 * (1. - smoothstep(0., 3., length(v_pos.xy)))), 1.);
        return;
    }
    vec3 V = normalize(g_cam_pos.xyz - v_pos), N = vec3(0, 1, 0);
    float wet = smoothstep(.42, .60, smoke(vec3(v_pos.xz * .055, .3)) + .25 * (smoke(vec3(v_pos.xz * .4, .7)) - .5));
    float tone = .5 + .8 * (smoke(vec3(v_pos.xz * .7, .1)) - .5) + .6 * (smoke(vec3(v_pos.xz * .1, .5)) - .5);
    vec2 jt = abs(fract(v_pos.xz / vec2(3., 4.) + .5) - .5) * vec2(3., 4.);
    tone *= 1. - .6 * smoothstep(.05, .02, min(jt.x, jt.y)) * (1. - wet);
    vec3 alb = (vec3(.20) + g_pal[1].rgb * .06) * tone * mix(1., .35, wet);
    vec3 L = u_light - v_pos; L = normalize(L);
    float sh = shadowPCF(v_pos + L * .1, vec3(0.), 1.6);
    vec3 c = directLight(N, V, L, backColor() * u_back * 9. * sh, alb, 0., mix(.6, .35, wet));
    float kc = clamp(round((1. - v_pos.z) / 2.), 0., 27.);
    for (float j = -1.; j <= 1.; j++) {
        float k = clamp(kc + j, 0., 27.); vec4 g = u_ring[int(k)];
        vec2 q = vec2(max(abs(v_pos.x) - 4.4, 0.), v_pos.z - 1. + 2. * k);
        c += ledColor(k) * alb * g.w * 2.2 / (dot(q, q) + .35);
    }
    float F = mix(.10, .85, wet) * mix(.45, 1., pow(1. - V.y, 4.));
    o = vec4(c * exp(-max(length(v_pos - g_cam_pos.xyz) - 6., 0.) * .035), 1. - F);
}
