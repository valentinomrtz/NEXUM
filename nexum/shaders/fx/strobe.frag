// Beat strobe: the room dims between hits and the picture itself flashes (never a flat white frame).
#include "fx/common.glsl"
uniform float u_flash;
void main() {
    vec3 c = S(v_uv);
    float v = 1. - dot(toP(v_uv), toP(v_uv)) * .5;
    vec3 f = c * (1. + 4.5 * u_flash * u_amt) + mix(vec3(1.), g_pal[4].rgb, .6) * .22 * u_amt * u_flash * u_flash * v;
    f = min(f, max(c, 14.));
    o = vec4(mix(c, f * mix(.16, 1., sqrt(u_flash)), u_amt), 1.);
}
