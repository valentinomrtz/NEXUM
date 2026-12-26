#include "scenes/foundry_common.glsl"
#include "common/pbr.glsl"
#include "common/shadow.glsl"
in vec3 v_pos, v_n, v_obj, v_on; in vec2 v_uv; flat in float v_id; out vec4 o;
uniform sampler3D u_smoke;
uniform float u_kind;
float N3(vec3 p) { return texture(u_smoke, p).r; }
void main() {
    vec3 N = normalize(v_n), V = normalize(eye() - v_pos); float dist = length(eye() - v_pos);
    if (u_flip < 0. && v_pos.y < 0.) discard;
    if (dot(N, V) < 0.) N = -N;
    float kind = floor(v_uv.x * .5 + .001);
    vec3 q = v_obj, an = abs(v_on);
    vec2 f = an.z > .6 ? q.xy : (an.x > .6 ? q.zy : q.xz);
    // wear: rust blooms, drips, brushed scratches, chipped bevels
    float big = N3(q * .11), mid_ = N3(q * .42), fine = N3(q * 1.7);
    float drip = N3(vec3(f.x * .9, f.y * .06, 2.)) * step(an.y, .6);
    float scratch = N3(vec3(f.x * .12, f.y * 2.6, .4)) * .6 + N3(vec3(f.y * .1, f.x * 3.1, .8)) * .4;
    float bevel = smoothstep(.985, .85, max(an.x, max(an.y, an.z))) * step(.001, 1. - max(an.x, max(an.y, an.z)));
    float rust = smoothstep(.54, .70, big * .5 + mid_ * .35 + fine * .15 + .16 * (drip - .5) + .04);
    vec3 rustC = mix(g_pal[1].rgb * .25, vec3(.075, .065, .06), .6) * (.5 + 1.1 * fine), alb; float metal, rough;
    if (kind == 1.) { alb = vec3(.62) * (.75 + .5 * scratch); metal = 1.; rough = .17 + .30 * scratch; rust *= .35; }
    else if (kind == 2.) {
        float st = smoothstep(.47, .53, abs(fract((f.x + f.y) * 1.3) - .5) * 2.);
        alb = mix(vec3(.018), mix(g_pal[2].rgb, g_pal[3].rgb, .5) * .75, st); metal = .1; rough = .42; rust *= .8;
    } else if (kind == 4.) { alb = mix(vec3(.06), g_pal[1].rgb * .10, .3) * (.7 + .6 * mid_); metal = .25; rough = .38 + .2 * fine; }
    else { alb = vec3(.20) * (.6 + .8 * mid_); metal = .85; rough = .36 + .32 * fine; }
    alb = mix(alb, vec3(.55), bevel * .7 * smoothstep(.4, .6, fine + .1)); metal = mix(metal, 1., bevel * .7);
    alb = mix(alb, rustC, rust); metal *= 1. - .85 * rust; rough = mix(rough, .85, rust);
    float grime = mix(.35, 1., smoothstep(0., 2.2, v_pos.y));
    alb *= grime;
    N = normalize(N + .10 * (vec3(mid_, fine, scratch) - .5) * (1. + rust) * exp(-dist * .05));

    float ao = mix(.5, 1., smoothstep(0., 1.5, v_pos.y));
    vec3 c = envLight(N, V, alb, metal, rough, ao);
    bool mirrored = u_flip < 0.;             // the reflection gets the cheap version
    float sh = mirrored ? .4 : shadowPCF(v_pos, N, 1.8);
    vec3 key = mix(g_pal[4].rgb, g_pal[3].rgb, .2) * 6. * u_key;
    c += directLight(N, V, u_light_dir, key * sh, alb, metal, rough);
    for (int i = 0; i < PRESSES; i++) {
        vec3 L = u_lights[i].xyz + vec3(0., .1, 0.) - v_pos; float d2 = dot(L, L);
        if (d2 > 130. * (i == 0 ? 2.5 : 1.)) continue;
        c += directLight(N, V, L / sqrt(d2), mix(g_pal[1].rgb, g_pal[2].rgb, .4) * u_lights[i].w * 9. / (d2 + .5), alb, metal, max(rough, .25));
    }
    // furnace behind everything: strong rim
    vec3 F = vec3(clamp(v_pos.x, -6., 6.), clamp(v_pos.y, 3., 13.), -25.) - v_pos; float fd = length(F);
    c += directLight(N, V, F / fd, mix(g_pal[1].rgb, g_pal[2].rgb, .5) * (.6 + u_amt.y) * (1. + bass + u_sway.w) * 26. / (fd * fd * .3 + 4.), alb, metal, max(rough, .3));
    for (int i = 0; i < 4 && !mirrored; i++) {
        vec3 bp, bd; beacon(i, bp, bd);
        vec3 L = bp - v_pos; float d = length(L); L /= d;
        c += directLight(N, V, L, g_pal[3].rgb * u_amt.w * 60. * smoothstep(.93, .985, dot(-L, bd)) / (d * d * .2 + 3.), alb, metal, rough);
    }
    if (u_kind == 3.) c += (envLight(N, V, vec3(.75), 1., .28, 1.) * 1.6 + directLight(N, V, normalize(vec3(-v_pos.x, 2., 9.)), g_pal[3].rgb * 3.5, vec3(.6), 1., .4)) * (1. - .6 * rust);   // keep the drive train legible
    if (kind == 3.) {
        float h = u_lights[int(v_id)].w / (v_id < .5 ? 3. : 1.), crust = smoothstep(.42, .62, mid_ * .6 + fine * .4);
        c = heatColor(.35 + .35 * h - .35 * crust) * (1.6 + 3.2 * h) * mix(1., .35, crust);
    }
    o = vec4(c * exp(-dist * .012), 1.);
}
