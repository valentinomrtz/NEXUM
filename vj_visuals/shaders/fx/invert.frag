// Negative that keeps the hue: lightness flips, colours stay in the palette. u_flash is the shared, rate-limited beat flash.
#include "fx/common.glsl"
uniform float u_flash;
void main() {
    vec3 c = S(v_uv), t = squash(c * 1.6);
    vec3 lab = toLab(t);
    vec3 n = fromLab(vec3(clamp(1. - .76 * lab.x, .30, .92), lab.yz * 1.5));
    n = expand(n * mix(vec3(1.), .35 + g_pal[3].rgb, .45)) * .62;
    float r = 1.12 * sqrt(u_amt * u_flash) - .04;              // closes back to the centre as the flash dies
    o = vec4(mix(c, n, smoothstep(.02, -.02, length(toP(v_uv)) - r)), 1.);
}
