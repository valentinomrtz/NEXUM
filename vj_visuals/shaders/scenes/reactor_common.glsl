#include "common/noise.glsl"
uniform float u_open, u_kick, u_core, u_lights;
uniform vec3 u_light;
uniform mat4 u_core_inv;
const float CORE_R = .80;
vec3 hotColor() { return mix(g_pal[1].rgb, g_pal[2].rgb, .22); }
float corePower() { return (.45 + 1.1 * u_core) * (.55 + .35 * bass + 1.1 * u_kick * u_kick + .6 * buildup + .7 * drop); }
// Shell plates: which one covers a direction (xyz = its centre), and how much of the core light passes there.
vec3 plateCentre(vec3 d) {
    float lat = asin(clamp(d.y, -1., 1.)), al = abs(lat);
    if (al > 1.) return vec3(0., sign(lat), 0.);
    float n = al < .56 ? 12. : 10., m = al < .56 ? .325 : .79;
    float lon = (floor(atan(d.x, d.z) / TAU * n) + .5) * TAU / n;
    return vec3(cos(m) * sin(lon), sign(lat) * sin(m), cos(m) * cos(lon));
}
float shellGap(vec3 d) {
    float al = abs(asin(clamp(d.y, -1., 1.)));
    float n = al < .56 ? 12. : 10.;
    float lonGap = abs(fract(atan(d.x, d.z) / TAU * n) - .5) * 2.;
    float g = max(smoothstep(.76, .9, lonGap), 1. - smoothstep(.14, .21, al));
    g = max(g, 1. - smoothstep(.02, .10, abs(al - .56)));
    g *= smoothstep(1.02, .94, al);
    return mix(g, 1., sat(u_open * 1.3));
}
