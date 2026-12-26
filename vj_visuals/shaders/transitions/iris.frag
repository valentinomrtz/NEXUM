// A rounded hexagon opens from the centre with a hot glowing rim that bends the light around it.
#include "transitions/common.glsl"
float hex(vec2 p, float r) { p = abs(p); return max(p.y, dot(p, vec2(.8660254, .5))) - r; }
void main() {
    vec2 p = rot(u_t * 1.1) * toP(v_uv);
    float R = u_t * 1.32 - .14, d = mix(hex(p, R), length(p) - R * 1.08, .35);
    d += .012 * noise(vec3(p * 6., flow)) * bell(u_t);
    float k = smoothstep(0., .08, u_t) * smoothstep(1., .92, u_t);
    vec2 n = toP(v_uv) / max(length(toP(v_uv)), 1e-3) / vec2(u_aspect, 1.);
    float bend = exp(-abs(d) * 16.) * .07 * k;
    vec3 c = d < 0. ? B(.5 + (v_uv - .5) * mix(1.35, 1., u_t) + n * bend) : A(v_uv - n * bend);
    vec3 rim = mix(g_pal[2].rgb, g_pal[4].rgb, exp(-abs(d) * 150.));
    c += rim * (exp(-abs(d) * 130.) * 5. + exp(-abs(d) * 22.) * .55) * k;
    c += palCycle(.3) * exp(-abs(abs(d - .055)) * 260.) * 1.2 * k;      // thin outer line
    o = vec4(c, 1.);
}
