// Anamorphic flare composite: long tinted streak + a tight hot one.
#include "fx/common.glsl"
uniform sampler2D u_long, u_short;
void main() {
    vec3 l = textureLod(u_long, v_uv, 0.).rgb, s = textureLod(u_short, v_uv, 0.).rgb;
    vec3 tint = mix(g_pal[2].rgb, vec3(.25, .55, 1.), .35);
    tint /= max(luma(tint), .12);
    vec3 add_ = mix(l, luma(l) * tint, .7) * 4.2 + s * mix(vec3(1.), tint, .4) * .8;
    add_ /= 1. + luma(add_) * .9;
    o = vec4(S(v_uv) * (1. - .12 * u_amt) + add_ * u_amt * (.75 + .6 * kick), 1.);
}
