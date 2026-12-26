// Hexagonal glass tiles, each one a small lens. They grow with the amount and breathe with the spectrum.
#include "fx/common.glsl"
vec4 hexCell(vec2 p) {                                         // xy: offset from the centre, zw: centre
    const vec2 s = vec2(1.7320508, 1.);
    vec4 c = floor(vec4(p, p - vec2(.8660254, .5)) / s.xyxy) + .5;
    vec4 h = vec4(p - c.xy * s, p - (c.zw + .5) * s);
    return dot(h.xy, h.xy) < dot(h.zw, h.zw) ? vec4(h.xy, c.xy * s) : vec4(h.zw, (c.zw + .5) * s);
}
void main() {
    float size = mix(12., 92., u_amt * sqrt(u_amt)) * PX;
    vec4 h = hexCell(toP(v_uv) / size);
    vec2 a = abs(h.xy);
    float e = .5 - max(a.y, dot(a, vec2(.8660254, .5)));       // distance to the rim, 0 .. 0.5
    float id = hash12(h.zw * 3.1 + 11.);
    vec2 cc = h.zw * size, off = h.xy * size;
    vec3 avg = vec3(0.);
    for (int i = 0; i < 6; i++) { float t = float(i) * TAU / 6.; avg += S(toUV(cc + .30 * size * vec2(cos(t), sin(t)))); }
    avg /= 6.;
    vec3 lens = S(toUV(cc + off * mix(.55, 1.6, smoothstep(.0, .5, .5 - e))));
    vec3 c = mix(lens, avg, .62);
    float rim = 1. - smoothstep(0., .13, e), facing = dot(normalize(h.xy + 1e-4), vec2(-.55, .83));
    c *= 1. + rim * facing * .85;                              // bevel catches the light
    c *= .82 + .55 * spec(id) * (.4 + id) + .12;
    c *= mix(.25, 1., smoothstep(0., .035 + 1.2 * PX / size, e));
    o = vec4(mix(S(v_uv), c, ease(u_amt / .18)), 1.);
}
