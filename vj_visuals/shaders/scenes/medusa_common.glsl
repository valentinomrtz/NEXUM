#include "common/noise.glsl"
// Large areas follow a kick with a ~50 ms attack: a pulse, not a strobe.
uniform float u_hit;
#undef kick
#define kick u_hit
uniform float u_glow, u_rays, u_burst;   // u_burst: seconds since the drop
uniform vec4 u_hero;                     // centre of the hero bell
vec3 water(vec3 rd) {
    float h = rd.y * .5 + .5;
    vec3 c = mix(g_pal[1].rgb * .05 + g_pal[0].rgb, g_pal[1].rgb * .24, smoothstep(.28, .6, h));
    c = mix(c, mix(g_pal[1].rgb, g_pal[2].rgb, .3) * .66, smoothstep(.52, .8, h));
    return c * mix(.28, 1.02, energy);   // breakdowns sink into deeper water
}
// Distance haze: how much light from depth z still reaches us
float clearness(float z) { return exp(-max(z - 5., 0.) * .085); }
