// Frilly oral arms: ruffled ribbons, gl_InstanceID = arm
#include "scenes/medusa_body.glsl"
in vec2 in_uv;
out vec3 v_pos, v_n; out vec2 v_uv; flat out float v_id;
vec3 arm(float s, float w, float id) {
    float a = id * TAU / 5. + u_char.x;
    vec3 o; mat3 B; body(flow - s * 1.5, u_phase - s * .6, o, B);
    float c = squeeze(u_phase - s * .6 - .1) * u_pulse;
    vec2 d = vec2(sin(a), cos(a));
    float L = 2.9 * u_len * (.8 + .3 * fract(id * .618));
    vec3 p = vec3(d.x, 0., d.y) * (.10 + .16 * s * (1. - .5 * c)) + vec3(0., .30 - L * s, 0.);
    p += sway(s, id + 20. + u_char.x) * 1.1;
    float wide = .30 * smoothstep(0., .12, s) * (1. - .85 * s);
    vec3 t = vec3(d.y, 0., -d.x), n = vec3(d.x, 0., d.y);
    float tw = s * 3.2 + sin(flow * .2 + id) * .6;
    vec3 side = t * cos(tw) + n * sin(tw), up = n * cos(tw) - t * sin(tw);
    // frills: the edge is longer than the spine, so it buckles
    float e = w * w, ph = s * 58. + 3. * sin(s * 13. + id) - flow * 1.1;
    p += side * w * wide * (1. + .25 * sin(ph * .5)) + up * wide * e * (.55 * sin(ph + w * 1.5) + .3 * sin(ph * 2.3 + id));
    p.y += wide * e * .35 * cos(ph);
    return o + B * p * u_place.w;
}
void main() {
    float id = float(gl_InstanceID), s = in_uv.x, w = in_uv.y * 2. - 1.;
    v_pos = arm(s, w, id);
    v_n = cross(arm(s + .002, w, id) - v_pos, arm(s, w + .05, id) - v_pos);
    v_uv = vec2(s, w); v_id = id;
    gl_Position = g_viewproj * vec4(v_pos, 1.);
}
