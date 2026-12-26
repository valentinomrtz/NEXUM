#include "scenes/skull_common.glsl"
in vec2 v_uv; out vec4 o;
void main() {
    vec2 p = (v_uv - .5) * vec2(resolution.x / resolution.y, 1.) * 2.;
    vec4 hc = g_viewproj * vec4(0., .05, -.9, 1.);
    p -= hc.xy / hc.w * vec2(resolution.x / resolution.y, 1.);
    float r = length(p), a = atan(p.x, p.y);
    // breathing haze behind the head
    float n = fbm(vec3(p * 1.1, flow * .12), 4) + .5 * fbm(vec3(p * 2.7 + 5., flow * .2), 3);
    float m = .35 + n * .9;
    vec3 c = (g_pal[1].rgb * smoothstep(.75, .25, m) + g_pal[2].rgb * smoothstep(.45, 1., m)) * (.025 + .30 * exp(-r * r * 1.5)) * (.55 + .6 * n + .3 * bass + .3 * u_peak);
    c *= mix(.35, 1., smoothstep(.35, .95, r));
    c += g_pal[0].rgb * .5;
    // light shafts from behind
    float s = noise(vec3(cos(a) * 3.1, sin(a) * 3.1, flow * .25)) + .6 * noise(vec3(cos(a) * 8., sin(a) * 8., flow * .4));
    c += g_pal[2].rgb * pow(sat(.5 + .6 * s), 3.) * exp(-r * .9) * (.10 + .22 * u_peak + .35 * kick);
    // halo: the spectrum as a crown of needles
    float w = 1. / 128., ang = abs(a) / PI, id = floor(ang / w), f = abs(fract(ang / w) - .5);
    float lev = spec(.02 + .96 * (1. - (id + .5) * w));
    float r0 = .90 + .02 * kick + .10 * drop, len = .03 + .46 * lev * (1. + .4 * drop);
    float px = 2.5 / resolution.y;
    float needle = smoothstep(.34, .22, f) * smoothstep(px, -px, r - r0 - len) * smoothstep(-px, px, r - r0);
    vec3 hcol = pal(.15 + .8 * lev);
    c += hcol * needle * (.5 + 2.2 * lev) * u_halo * 1.3 * mix(1., .45, sat((r - r0) / len));
    c += mix(g_pal[2].rgb, g_pal[4].rgb, .5) * smoothstep(px * 1.6, 0., abs(r - r0 + .025)) * .9 * u_halo;
    c += g_pal[1].rgb * exp(-abs(r - r0) * 9.) * .35 * u_halo * (1. + kick);
    o = vec4(c, 1.);
}
