// Light trails. max() instead of add: energy can never build up, whatever the scene does.
#include "fx/common.glsl"
uniform sampler2D u_prev;
void main() {
    vec2 p = toP(v_uv);
    p = rot(.0035 * u_step * u_amt * sin(flow * .21)) * p * (1. - (.0025 + .007 * u_amt + .006 * kick * u_amt) * u_step);
    vec3 h = clean(textureLod(u_prev, toUV(p), 0.).rgb);
    float m = max(h.r, max(h.g, h.b));
    h = hueRotate(h, .016 * u_step);
    h *= m / max(max(h.r, max(h.g, h.b)), 1e-5);               // hue drift keeps the peak level
    float tau = mix(5., 42., u_amt * u_amt) * mix(1.15, .10, m / (.6 + m));  // persistence in 1/60 s; hot parts cool down first
    vec3 glow = palCycle(flow * .06);                          // and turn into palette colour
    h *= mix(vec3(1.), glow / max(glow.r, max(glow.g, glow.b)), .05 * u_step);
    h = min(h, m) * exp(-u_step / tau) * smoothstep(0., .12, u_amt);
    vec3 c = clean(S(v_uv));
    o = vec4(max(c, h - .0015 * u_step), 1.);
}
