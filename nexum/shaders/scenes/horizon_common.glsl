#include "common/noise.glsl"
uniform float u_height, u_wire, u_sun, u_fog;
const vec3 SUN = normalize(vec3(0., .17, -1.));
vec3 skyColor(vec3 rd) {
    float h = max(rd.y, 0.);
    vec3 c = mix(g_pal[1].rgb * .55, g_pal[3].rgb * .10, smoothstep(0., .28, h));
    c = mix(c, g_pal[0].rgb, smoothstep(.12, .75, h));
    c += g_pal[2].rgb * .5 * exp(-h * 16.);
    float d = dot(rd, SUN);
    c += mix(g_pal[1].rgb, g_pal[2].rgb, .5) * pow(max(d, 0.), 24.) * (.35 + .5 * kick) * u_sun * 1.6;
    return c;
}
