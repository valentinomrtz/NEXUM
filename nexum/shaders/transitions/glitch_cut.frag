// Signal break: blocks of B punch through A in steps, with torn slices and channel offsets.
#include "transitions/common.glsl"
void main() {
    float k = bell(u_t), st = floor(u_t * 14.) + u_seed;
    float row = floor(v_uv.y * mix(9., 24., hash11(st))), h = hash12(vec2(row, st));
    float tear = h < .55 * k ? (hash12(vec2(row, st + 4.)) - .5) * .45 * k : 0.;
    float ca = k * (.006 + abs(tear) * .16);
    vec2 u = v_uv + vec2(tear, 0.);
    vec2 g = floor(v_uv * vec2(6. * u_aspect, 6.));
    if (hash12(g + st) < .5) g = floor(v_uv * vec2(18. * u_aspect, 18.)) + 50.;
    float pick = step(hash12(g * 1.31 + u_seed) * .84 + .08, u_t);      // each block switches once and stays
    if (hash12(g + st * 3.1) < .22 * k) pick = 1. - pick;               // some flicker
    vec3 a = vec3(A(u + vec2(ca, 0.)).r, A(u).g, A(u - vec2(ca, 0.)).b);
    vec3 b = vec3(B(u + vec2(ca, 0.)).r, B(u).g, B(u - vec2(ca, 0.)).b);
    vec3 c = mix(a, b, pick);
    if (hash12(g * 2.7 + st) < .07 * k) c = palCycle(hash12(g + st)) * (.25 + 2. * luma(c));
    o = vec4(c, 1.);
}
