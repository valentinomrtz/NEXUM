#include "scenes/lasers_common.glsl"
#include "common/env.glsl"
#include "common/pbr.glsl"
in vec3 v_pos, v_n; in vec2 v_uv; flat in float v_k; out vec4 o;
uniform float u_kind;     // 0 truss, 1 LED strip, 2 stage, 3 stone, 4 mirror halo
uniform mat4 u_stone; uniform vec4 u_facets[80]; uniform int u_nfacets;
// Trace a ray through the convex cut stone (planes in its own space), bouncing by total internal
// reflection, and split red/green/blue where it leaves.
vec3 gem(vec3 ro, vec3 rd, vec3 N) {
    mat3 M = mat3(u_stone); float s2 = dot(M[0], M[0]);
    vec3 p = (v_pos - u_stone[3].xyz) * M / s2, d = normalize(refract(rd, N, 1. / 2.2) * M), acc = vec3(0.), w = vec3(1.);
    p -= normalize(N * M) * 1e-3;
    for (int b = 0; b < 4; b++) {
        float t = 1e9; vec3 n = vec3(0, 1, 0);
        for (int i = 0; i < u_nfacets; i++) {
            float dn = dot(d, u_facets[i].xyz); if (dn <= 1e-4) continue;
            float ti = (u_facets[i].w - dot(p, u_facets[i].xyz)) / dn;
            if (ti < t) { t = ti; n = u_facets[i].xyz; }
        }
        p += d * max(t, 0.);
        vec3 leave; float cosi = dot(d, n);
        for (int k = 0; k < 3; k++) {
            vec3 e = refract(d, -n, 2.1 + .12 * float(k));
            leave[k] = dot(e, e) > .5 ? sampleEnv(normalize(M * e), .02)[k] : 0.;
        }
        float F = dot(leave, vec3(1.)) > 0. ? .15 + .85 * pow(1. - cosi, 3.) : 1.;
        acc += w * leave * (1. - F); w *= F;
        d = reflect(d, n); p += d * 1e-3;
    }
    return acc + w * sampleEnv(normalize(M * d), .1);
}
void main() {
    vec3 N = normalize(v_n), E = eye() - v_pos, V = normalize(E); float d = length(E);
    if (dot(N, V) < 0. && u_kind != 3.) N = -N;
    vec3 c;
    if (u_kind == 1.) {
        float s = 1. - abs(v_uv.x * 2. - 1.);                 // 0 at the feet, 1 at the apex
        float run = fract(s * 1.0 - g_beat.x * .5 - .5 * mod(g_beat.z, 2.) + v_k * .125);
        float p = pow(run, 6.) * (.15 + .85 * u_amt.w) + .06 + .9 * buildup * step(1. - s, buildup) + u_burst;
        c = palCycle(.1 + v_k * .06 + s * .25) * p * 5.;
    } else if (u_kind == 3.) {
        vec3 R = reflect(-V, N);
        c = gem(eye(), -V, N) * 1.5 + sampleEnv(R, .02) * (.10 + .9 * fresnel(N, V, 5.));
        c *= 1. + 2. * u_burst + .6 * kick;
        c += palCycle(.5 + .5 * dot(N, vec3(.3, .6, .2)) + flow * .05) * (.04 + 1.8 * pow(u_ctl.y, 3.) + 1.2 * u_burst + .15 * kick);
        c += g_pal[4].rgb * pow(sat(dot(R, normalize(vec3(.3, .8, .5)))), 60.) * 8.;
    } else {
        bool mirror = u_kind == 4.;
        vec3 alb = mirror ? vec3(.9) : vec3(.42); float rough = mirror ? .06 : .32;
        c = envLight(N, V, alb, 1., rough, mirror ? 1. : .55) * (mirror ? 1.3 : .55);
        vec3 L = u_crystal - v_pos; float ld = length(L);
        c += directLight(N, V, L / ld, palCycle(.35 + flow * .03) * (60. + 220. * u_burst + 120. * u_ctl.y * u_ctl.y) / (ld * ld + 6.), alb, .8, .4);
        vec3 W = vec3(0., 8., -40.) - v_pos;
        c += directLight(N, V, normalize(W), g_pal[1].rgb * 3., alb, .8, .45);
        if (mirror) c += palCycle(v_uv.y / 64. + flow * .1) * (.25 + 6. * pow(fract(v_uv.y / 64. * 2. - g_beat.y), 8.)) * (.4 + u_amt.w);
        if (u_kind == 2. && N.y < .5) c += palCycle(.2 + v_pos.y * .3) * smoothstep(.36, .44, fract(v_pos.y * 2.)) * (.6 + 2.5 * kick);
    }
    vec3 fog = mix(g_pal[1].rgb, g_pal[3].rgb, .3) * .05 * u_ctl.w;
    o = vec4(mix(fog, c, exp(-d * .022)), 1.);
}
