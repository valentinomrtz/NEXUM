// Neon outline: luminance + colour gradients become glowing tubes while the picture dims behind them.
#include "fx/common.glsl"
vec3 E(vec2 u) { vec3 c = S(u); return log2(1. + c * 6.) * .45; }
float grad(float r, out vec2 dir) {
    vec2 e = r * vec2(1. / u_aspect, 1.);
    vec3 l = E(v_uv - vec2(e.x, 0)), R = E(v_uv + vec2(e.x, 0)), d = E(v_uv - vec2(0, e.y)), t = E(v_uv + vec2(0, e.y));
    vec3 a = E(v_uv - e), b = E(v_uv + e), c = E(v_uv + e * vec2(1, -1)), f = E(v_uv + e * vec2(-1, 1));
    vec3 gx = (R - l) * 2. + b - f + c - a, gy = (t - d) * 2. + b - c + f - a;
    dir = vec2(luma(gx), luma(gy));
    return sqrt(dot(gx, gx) + dot(gy, gy)) * .25;
}
void main() {
    vec2 d0, d1;
    float line = smoothstep(.05, .34, grad(1.5 * PX, d0));
    float halo = grad(6. * PX, d1);
    vec3 src = S(v_uv);
    vec3 tint = palCycle(atan(d1.y, d1.x) / TAU + length(toP(v_uv)) * .5 - flow * .06);
    tint = mix(tint, src / (max(src.r, max(src.g, src.b)) + 1e-3), .3);
    vec3 glow = tint * (line * (2.6 + 2.2 * kick) + halo * halo * 1.1) + line * line * .10;
    o = vec4(src * mix(1., .05, ease(u_amt * 1.15)) + glow * u_amt, 1.);
}
