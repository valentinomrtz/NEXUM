#include "scenes/bloom_common.glsl"
#include "common/pbr.glsl"
#include "common/shadow.glsl"
uniform vec3 u_key;
in vec3 v_pos, v_n; in vec2 v_uv; in vec4 v_k; out vec4 o;
// Midrib with side veins that branch off and curve to the tip, plus a fine net between them.
float veinField(vec2 p, out float relief) {
    float au = abs(p.x), side = p.y * 11. - au * (3.2 - 1.6 * p.y) - .5 * au * au;
    float mid = exp(-au * au * 1100. / (1. + 6. * (1. - p.y)));
    float a = abs(fract(side) - .5) * 2., w1 = fwidth(side) * 2.;
    float lat = smoothstep(.80 - w1, 1., a) * smoothstep(.98, .6, au) * smoothstep(0., .07, au + .03) * (1. - .5 * au) / (1. + w1 * 4.);
    float s2 = side * 4. + au * 9. + sin(p.y * 40. + au * 13.) * .35, w2 = fwidth(s2) * 2.;
    float fine = smoothstep(.72 - w2, 1., abs(fract(s2) - .5) * 2.) * .35 / (1. + w2 * 6.);
    relief = lat + mid;
    return sat(mid + lat * .75 + fine);
}
void main() {
    vec3 V = normalize(g_cam_pos.xyz - v_pos), N = normalize(v_n);
    float k = v_k.x, rnd = v_k.y, sepal = step(1.1, k), relief;
    if (dot(N, V) < 0.) N = -N;
    vec2 p = v_uv;
    float vein = veinField(p, relief) * u_veins * 1.4;
    vec3 dpx = dFdx(v_pos), dpy = dFdy(v_pos);
    N = normalize(N - (dFdx(relief) * normalize(dpx) + dFdy(relief) * normalize(dpy)) * .35 * u_veins);
    float nv = max(dot(N, V), 0.), edge = smoothstep(.62, 1., abs(p.x)) + smoothstep(.90, 1., p.y);

    // Pigment: hot heart, saturated body, second colour bleeding in from tip and rim.
    float n = noise(vec3(p * vec2(1.6, 2.4), rnd * 30.)) * .5 + .5;
    float t = p.y + .22 * (n - .5) + .22 * abs(p.x);
    vec3 deep = g_pal[1].rgb * mix(vec3(1.), g_pal[1].rgb, .8) * .8;
    vec3 body = mix(deep, mix(g_pal[1].rgb, g_pal[2].rgb, smoothstep(.75, 1.15, t)), smoothstep(.35, .95, t));
    vec3 alb = mix(mix(g_pal[3].rgb, g_pal[4].rgb, .2), body, smoothstep(.0, .30, p.y + .12 * k));
    alb = mix(alb, g_pal[1].rgb * .16 + g_pal[3].rgb * .05, sepal * .9);
    float speck = smoothstep(.45, .7, noise(vec3(p.x * 9., p.y * 13., rnd * 50.))) * smoothstep(.55, .1, p.y);
    alb = mix(alb, g_pal[3].rgb * .6, speck * .6 * (1. - sepal)) * (1. - .35 * vein) * (.75 + .5 * rnd);

    // Deep between the petals it is dark; the heart itself glows and shines through them.
    float ao = mix(.03, 1., pow(smoothstep(.08, .98, p.y), 1.9)) * mix(.85, 1., k);
    if (v_k.w > .5) ao = 1.;
    float sh = v_k.w > .5 ? 1. : shadowPCF(v_pos, N, 6.);
    vec3 L = u_key, key = mix(g_pal[4].rgb, g_pal[3].rgb, .10) * 2.7;
    float nl = dot(N, L);
    vec3 c = alb * key * sat(nl * .85 + .15) * mix(.08, 1., sh) * ao * .34;
    c += alb * sqrt(alb) * key * sat(-nl) * mix(.3, 1., sh) * (1. - .7 * vein) * .30 * ao;                 // lit from behind
    vec3 heart = vec3(0., .35, 0.) - v_pos; float hd = dot(heart, heart);
    float through = pow(sat(.5 + .5 * abs(dot(N, normalize(heart)))), 2.) / (.22 + hd * 1.7);
    vec3 inner = mix(mix(g_pal[3].rgb, g_pal[4].rgb, .25), g_pal[1].rgb, smoothstep(.05, 1.1, hd)) * through * u_inner * (.25 + .30 * bass + .45 * kick + .5 * drop);
    c += (alb + .10 * body) * inner * (1. - .65 * vein) * (1. - .8 * sepal) * 2.4;
    c += envLight(N, V, alb, 0., .30, ao) * .45;
    // satin sheen and iridescent rim
    vec3 film = mix(g_pal[3].rgb, palCycle(.5 * (1. - nv) + .3 * p.y + .12 * rnd - flow * .02), .45) * (.2 + thinFilm(nv, 380. + 160. * n));
    c += film * (pow(1. - nv, 3.) * .40 + edge * edge * .28) * mix(.15, 1., ao) * (1. - .5 * sepal);
    c += directLight(N, V, L, key * sh, vec3(.02), 0., .30) * ao;
    // Veins light up as the ripple passes, and carry the last seconds of music outwards.
    float pulse = hist(.12 + .5 * abs(p.x), sat(k * .35 + p.y * .10));
    c += mix(g_pal[3].rgb, g_pal[2].rgb, smoothstep(.3, 1., p.y)) * vein * (.10 + 1.7 * pulse * pulse + 2.6 * v_k.z) * (1. - .6 * sepal) * mix(.3, 1., ao);
    c += body * v_k.z * .35 * p.y * p.y;
    if (v_k.w > .5) c += body * (.35 + .5 * kick);
    o = vec4(max(c, 0.), 1.);
}
