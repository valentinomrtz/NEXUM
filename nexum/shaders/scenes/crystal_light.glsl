#include "common/pbr.glsl"
uniform float u_burst, u_crack, u_glow, u_fire, u_shards, u_tint, u_flash;

// The luminous room behind the glass. Same function for the backdrop and for every refracted ray.
vec3 room(vec3 d) {
    vec3 f = normalize(-g_cam_pos.xyz), s = normalize(cross(f, vec3(0, 1, 0))), u = cross(s, f);
    float a = dot(d, f), t = flow * .06;
    vec3 l1 = normalize(f + s * (.55 * sin(t)) + u * (.10 + .16 * cos(t * 1.3)));
    vec3 l2 = normalize(f - s * (.60 + .12 * cos(t)) - u * (.30 + .15 * sin(t * .8)));
    vec3 l3 = normalize(f + s * (.68 + .1 * sin(t * .7)) - u * .34);
    vec3 c = g_pal[0].rgb + g_pal[1].rgb * .10 * (1. + d.y);
    float live = .55 + .55 * energy + .35 * bass;
    c += g_pal[1].rgb * .85 * live * pow(max(dot(d, l1), 0.), 9.);
    c += g_pal[2].rgb * .75 * live * pow(max(dot(d, l2), 0.), 16.);
    c += g_pal[3].rgb * .80 * live * pow(max(dot(d, l3), 0.), 16.);
    c += mix(g_pal[2].rgb, g_pal[3].rgb, .5) * (1.0 * u_flash + .3 * kick) * pow(max(a, 0.), 14.);
    return c;
}
