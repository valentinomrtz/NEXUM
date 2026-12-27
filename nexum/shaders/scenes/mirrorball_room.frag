#include "scenes/mirrorball_common.glsl"
#include "common/pbr.glsl"
in vec3 v_pos, v_n; in float v_fold; out vec4 o;
void main() {
    vec3 E = eye() - v_pos; float dist = length(E); vec3 V = E / dist, N = normalize(v_n);
#ifdef FLOOR
    float r = length(v_pos.xz); if (r > 12.6) discard;
    float a = atan(v_pos.x, v_pos.z), ringw = 1.35;
    float ring = floor(r / ringw), cells = max(6., floor(ring * 6.)), inlay = min(abs(fract(r / ringw) - .5) * ringw * 2., ringw);
    float dr = (.5 - abs(fract(r / ringw) - .5)) * ringw, da = (.5 - abs(fract(a / TAU * cells) - .5)) * TAU / cells * r;
    float seam = smoothstep(.035, .012, min(dr, ring < 1. ? 1. : da));
    float tone = hash12(vec2(ring, floor(a / TAU * cells) + 7.));
    vec3 c = g_pal[1].rgb * .02 * (.5 + tone) + mirrorLight(v_pos, 1.) * (.07 + .09 * tone);
    c += mix(g_pal[2].rgb, g_pal[4].rgb, .3) * seam * .35 * (.4 + bass);
    c += g_pal[1].rgb * exp(-(12.6 - r) * .9) * .5 * (.5 + bass);
    float F = mix(.30, .9, pow(1. - V.y, 4.)) * mix(.75, 1.1, tone) * (1. - .5 * seam);
    o = vec4(c, 1. - sat(F));
#else
    if (dot(N, V) < 0.) N = -N;
    float ao = mix(.25, 1., smoothstep(.9, -.7, v_fold)), h = v_pos.y;
    vec3 velvet = mix(g_pal[1].rgb, g_pal[0].rgb, .45) * .40;
    float a = atan(v_pos.x, v_pos.z);
    // uplighters round the foot of the curtain, swelling with the bass
    float up = 0., k = floor(a / TAU * 16.);
    float ax = (fract(a / TAU * 16.) - .5) * TAU / 16. * 12.;
    up = exp(-ax * ax / (.35 + h * h * .16)) * exp(-h * .30) * (1. - exp(-h * 3.));
    vec3 upc = palCycle(mod(k, 4.) * .2 + .08 + flow * .02) * up * (1.5 + 2.2 * bass + 1.5 * u_burst.z);
    float sheen = pow(1. - sat(dot(N, V)), 3.);
    vec3 c = velvet * (.10 + envDiffuse(N) * .5) * ao + upc * (velvet * 2.2 + .10 + sheen * .5) * ao;
    vec3 L = u_hero.xyz - v_pos; float ld = length(L); L /= ld;
    c += mirrorLight(v_pos, 1.) * mix(.35, 1., ao) * (velvet * 1.6 + .22) * (.25 + .75 * sat(dot(N, L))) * 2.2;
    c += palCycle(.3 + flow * .04) * u_burst.x * (velvet + .03) * .55 * sat(dot(N, L)) * ao * (1. + kick);
    c += sheen * g_pal[2].rgb * .05 * ao;
    o = vec4(c, 1.);
#endif
}
