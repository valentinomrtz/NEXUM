#include "scenes/skull_common.glsl"
in vec2 v_uv; out vec4 o;
void main() {
    float r = length(v_uv), a = atan(v_uv.x, v_uv.y);
    float beat_ = .6 + .5 * bass + .9 * kick + 1.5 * drop;
    vec3 c = mix(g_pal[2].rgb, g_pal[4].rgb, .55) * exp(-r * r * 90.) * 7.;
    c += g_pal[2].rgb * exp(-r * 5.5) * .9;
    float R = .30 + .05 * kick;                                        // iris: a tiny radial spectrum
    float lev = spec(.05 + .9 * abs(a) / PI);
    c += pal(.3 + .6 * lev) * smoothstep(.035, .0, abs(r - R - .10 * lev)) * 1.6;
    c += g_pal[1].rgb * smoothstep(.03, .0, abs(r - .52)) * step(.35, fract(a / TAU * 12. + flow * .3)) * .8;
    o = vec4(c * beat_ * smoothstep(1., .75, r), 1.);
}
