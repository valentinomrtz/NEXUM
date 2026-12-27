// The fold line slides in from the right (0..0.5), then from below (0.5..1).
#include "fx/common.glsl"
void main() {
    vec2 c = 1. - .5 * vec2(ease(u_amt * 2.), ease(u_amt * 2. - 1.));
    vec2 u = vec2(v_uv.x, 1. - v_uv.y);
    u = c - abs(u - c);                                        // keeps the left and the top half
    u.y = 1. - u.y;
    u += .05 * u_amt * vec2(sin(flow * .31), cos(flow * .23));
    o = vec4(S(u), 1.);
}
