#include "common/pbr.glsl"
#include "common/noise.glsl"
// Large areas follow a kick with a ~50 ms attack: a pulse, not a strobe.
uniform float u_hit;
#undef kick
#define kick u_hit
#define FLOOR_Y -1.32
uniform float u_backdrop, u_iris;
uniform vec4 u_hero;          // xyz centre, w radius
uniform vec4 u_ripples[4];    // per kick: x radius, y strength

// Coloured infinity cove. The bright halo sits behind the ball from any camera angle.
vec3 cove(vec3 rd) {
    vec3 f = -vec3(g_view[0][2], g_view[1][2], g_view[2][2]);
    vec3 s = vec3(g_view[0][0], g_view[1][0], g_view[2][0]);
    float side = dot(rd, s), up = rd.y - f.y;
    float n = noise(rd * 1.6 + vec3(0., flow * .06, 0.));
    float m = smoothstep(-.6, .6, side * .9 + up * .7 + n * .6);
    vec3 c = mix(g_pal[1].rgb, g_pal[2].rgb, m) * (.24 + .16 * n);
    c = mix(c, g_pal[3].rgb * .34, .55 * smoothstep(.1, .8, side - up * .4 + n * .3));
    c = mix(c, c * c * 1.3 + g_pal[0].rgb, .75 * smoothstep(.12, .7, abs(up)));
    // a big soft light disc on the back wall, swelling with the kick
    float d = length(vec2(side, rd.y - .02)), R = .27 + .018 * kick;
    vec3 h = mix(g_pal[2].rgb, g_pal[3].rgb, .35 + .5 * smoothstep(-.3, .3, up - side * .5));
    c = mix(c, h * (.95 + .5 * kick), smoothstep(.05, -.05, d - R) * (.35 + .6 * smoothstep(0., R, d)));
    c += h * exp(-max(d - R, 0.) * 7.) * .22;
    return c * (.35 + 1.3 * u_backdrop) * (1. - .3 * buildup);
}
