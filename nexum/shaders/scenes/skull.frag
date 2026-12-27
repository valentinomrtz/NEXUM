#include "scenes/skull_common.glsl"
#include "common/pbr.glsl"
#include "common/shadow.glsl"
uniform vec3 u_key;
in vec3 v_pos, v_n, v_rest, v_restn; in vec4 v_mat; in float v_band, v_away; out vec4 o;

// Engraving: a bus of parallel traces that follows the anatomy: contour lines around the eyes that sweep up into the
// temples, with 45 degree jogs. x: line coordinate, y: position along the line.
const float DENSITY = 13.;
vec2 traces(vec3 p) {
    p.x = sqrt(p.x * p.x + .0004);
    vec3 e = p - vec3(.33, .02, .62), t = p - vec3(.60, .42, -.12);
    float de = length(e), dt = length(t) * .8 + .16;
    const float k = .22;
    float h = clamp(.5 + .5 * (dt - de) / k, 0., 1.);
    float d = mix(dt, de, h) - k * h * (1. - h);
    float th = mix(atan(t.y, t.z), atan(e.y, e.x), h);
    d += .06 * smoothstep(.27, .36, d) * clamp((abs(fract(th * 1.3 + p.y * .7) - .5) - .25) * 5., -.5, .5);
    return vec2(d * DENSITY, th);
}
// x: engraved channel, y: the lit inlay in it
vec2 groove(vec3 p, out float idx) {
    vec2 q = traces(p);
    idx = floor(q.x);
    float n = 1.1 + mod(idx, 3.) * .4, f = fract(q.x) - .5, s = q.y * n + hash11(idx * 7.3) * 9., seg = floor(s), u = fract(s);
    float on = step(.36, hash12(vec2(idx, seg))), nx = step(.36, hash12(vec2(idx, seg + (u > .5 ? 1. : -1.))));
    if (idx < 4.) on = nx = 1.;                                                // unbroken rings around the orbits
    float w = clamp(fwidth(q.x), .001, .5);
    float end_ = min(u, 1. - u) / n * DENSITY * .45, r = length(vec2(f, end_)), pad = step(.5, abs(on - nx));
    vec2 line = smoothstep(vec2(.15, .06) + w, vec2(.15, .06) - w * .3, vec2(abs(f))) * on;
    vec2 node = smoothstep(vec2(.34, .20) + w, vec2(.34, .20) - w * .3, vec2(r)) * pad;      // pads where a run ends
    return max(line, node) * smoothstep(.6, .25, w);
}
void main() {
    if (u_slice.x > .04 && abs(v_band - round(v_band)) > 1e-3) discard;                  // triangles torn between two glitch bands
    vec3 V = normalize(g_cam_pos.xyz - v_pos), N = normalize(v_n);
    float ao = v_mat.x, cav = v_mat.y, tooth = step(.5, v_mat.z);

    vec3 rp = v_rest, toCore = vec3(0., .12, 0.) - v_pos;
    float cd = dot(toCore, toCore), core = (1. + .9 * drop + .8 * kick) / (.10 + cd * 1.6);
    if (!gl_FrontFacing) {                                            // inside of the shell, lit by the core
        N = -N;
        float nl = max(dot(N, normalize(toCore)), 0.), pit = .55 + .45 * noise(rp * 26.);
        vec3 c = g_pal[1].rgb * (.10 + core * nl * .55 * pit) + g_pal[4].rgb * pow(nl, 6.) * core * .10 * pit;
        o = vec4(c + envLight(N, V, g_pal[1].rgb * .6, .8, .4, .7) * .5, 1.);
        return;
    }
    float idx;
    vec2 g = groove(rp, idx);
    float face = smoothstep(.20, .30, rp.y - .55 * smoothstep(.35, .75, rp.z) * smoothstep(.45, .2, abs(rp.x)) + smoothstep(.35, .1, rp.z) * .35);
    g *= (1. - tooth) * smoothstep(.20, .26, length(vec3(abs(rp.x), rp.yz) - vec3(.60, .42, -.12))) * smoothstep(.3, .65, ao)
       * max(face, step(idx, 3.5) * step(-.45, rp.y));

    // Obsidian -> chrome -> gold
    float chrome = smoothstep(.0, .5, u_finish), gold = smoothstep(.5, 1., u_finish);
    vec3 tint = mix(mix(g_pal[4].rgb, vec3(luma(g_pal[4].rgb)), .3), mix(g_pal[3].rgb, g_pal[2].rgb, .25) * 1.15, gold);
    float metal = mix(chrome, 1., tooth);
    vec3 alb = mix(g_pal[1].rgb * .05 + .012, tint * .92, metal);
    alb = mix(alb, mix(g_pal[4].rgb, g_pal[3].rgb, .15 + .6 * gold), tooth);
    ao = mix(ao, sqrt(ao), tooth);
    float rough = mix(.10, .15, chrome) + .08 * tooth + .06 * noise(rp * 9.) + .10 * (1. - ao);
    rough = clamp(mix(rough, .45, g.x), .05, 1.);
    float socket = smoothstep(.27, .17, length(vec3(abs(rp.x), rp.yz) - EYE - vec3(.0, .0, -.02)));
    ao *= 1. - .8 * socket;
    float edge = smoothstep(.52, .8, cav);
    vec3 c = envLight(N, V, alb, metal, rough, ao * ao) * (1. + .8 * tooth);
    if (metal < .99) c += sampleEnv(reflect(-V, N), rough) * (.10 + .5 * fresnel(N, V, 4.)) * (1. - metal) * ao;

    float sh = shadowPCF(v_pos, N, 5.);
    c += directLight(N, V, u_key, g_pal[4].rgb * 3.5 * sh, alb, metal, max(rough, .22));
    // Coloured rims from behind, both sides: keep the silhouette alive on a wall.
    float rim = fresnel(N, V, 3.2) * (.35 + .65 * ao);
    c += rim * (g_pal[1].rgb * smoothstep(-.1, .8, N.x) + g_pal[2].rgb * smoothstep(-.1, .8, -N.x)) * (.9 + 1.3 * kick);
    // Broad coloured wrap fill, so shaded metal is never dead black.
    c += alb * ao * (g_pal[1].rgb * (.30 + .3 * N.x) + g_pal[2].rgb * (.22 - .2 * N.x) + g_pal[3].rgb * .14 * max(-N.y, 0.)) * (.35 + .5 * tooth);
    c *= 1. + edge * .25;

    // Eyes light their sockets from inside.
    vec3 ep = vec3(sign(rp.x) * EYE.x, EYE.yz), l = ep - rp;
    float d2 = dot(l, l), nl = max(dot(normalize(v_restn), normalize(l)), 0.);
    float eye = nl * .0035 / (d2 * 2. + .003) * smoothstep(.10, .01, d2) * (1.1 + 1.6 * bass + 1.8 * kick + 3. * drop);
    c += mix(g_pal[2].rgb, g_pal[1].rgb, smoothstep(.0, .10, d2)) * eye * 5.;

    // The engraving carries the spectrum outwards from the eyes, and every kick sends a wave through it.
    float k = fract(idx / 16.), lev = spec(.03 + .9 * k);
    float front = exp(-pow((idx / DENSITY - .2 - u_wave * 1.7) * 7., 2.)) * exp(-u_wave * 1.5);
    vec3 lc = pal(.12 + .75 * k);
    c *= 1. - .82 * g.x * smoothstep(0., .1, u_lines);
    c += lc * g.y * u_lines * (.7 + 6. * lev * lev + 9. * front + 2.5 * buildup * highs);
    c += g_pal[1].rgb * alb * max(dot(N, normalize(toCore)), 0.) * core * v_away * .4;
    
    // Glitch bands flash
    float cutOn = step(.001, abs(sliceShift(v_band)));
    c += cutOn * u_slice.x * pal(hash11(v_band + u_slice.y)) * .55 * (.3 + rim);
    o = vec4(max(c, 0.), 1.);
}
