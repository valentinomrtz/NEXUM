// Oily steel floor plates, blended over the mirrored machines.
#include "scenes/foundry_common.glsl"
#include "common/pbr.glsl"
#include "common/shadow.glsl"
in vec3 v_pos; out vec4 o;
uniform sampler3D u_smoke;
void main() {
    vec3 E = g_cam_pos.xyz - v_pos; float dist = length(E); vec3 V = E / dist;
    vec2 x = v_pos.xz, cell = x / vec2(2.4, 3.6);
    float wet = smoothstep(.44, .60, texture(u_smoke, vec3(x * .05, .15)).r + .3 * (texture(u_smoke, vec3(x * .3, .6)).r - .5));
    float grit = texture(u_smoke, vec3(x * .8, .3)).r;
    vec2 jt = abs(fract(cell) - .5) * vec2(2.4, 3.6); float gap = smoothstep(.05, .02, min(1.2 - jt.x, 1.8 - jt.y));
    // diamond tread, faded before it aliases
    vec2 t = x * 3.2; float alt = mod(floor(t.x) + floor(t.y), 2.); t = fract(t) - .5; t = rot(alt > .5 ? .785 : -.785) * t;
    float tread = smoothstep(.1, .0, length(t * vec2(1., 3.6)) - .30) * exp(-length(fwidth(x)) * 14.) * (1. - wet);
    vec3 N = normalize(vec3((grit - .5) * .25 + t.x * tread * .8, 1., (grit - .5) * .2 + t.y * tread * .8));
    N = normalize(mix(N, vec3(0, 1, 0), wet));
    vec3 alb = vec3(.13) * (.4 + grit) * (1. - .8 * gap) * mix(1., .4, wet); float rough = mix(.42 + .2 * grit, .12, wet), metal = mix(.7, .1, wet);
    vec3 c = envLight(N, V, alb, metal, max(rough, .4), .6) * .5;
    c += directLight(N, V, u_light_dir, mix(g_pal[4].rgb, g_pal[3].rgb, .2) * 6. * u_key * shadowPCF(v_pos, N, 1.8), alb, metal, max(rough, .3));
    for (int i = 0; i < PRESSES; i++) {
        vec3 L = u_lights[i].xyz + vec3(0., .5, 0.) - v_pos; float d2 = dot(L, L);
        c += directLight(N, V, L / sqrt(d2), mix(g_pal[1].rgb, g_pal[2].rgb, .4) * u_lights[i].w * 9. / (d2 + .5), alb, metal, max(rough, .3));
    }
    float F = mix(.16, .75, wet) * mix(.5, 1., pow(1. - V.y, 4.)) * (1. - gap);
    o = vec4(c * exp(-dist * .012), 1. - F);
}
