#include "scenes/mirrorball_common.glsl"
in vec3 in_pos;
out vec3 v_pos, v_n; out float v_fold;
// Velvet tent: vertical curtain that turns over into a pleated ceiling meeting above the ball.
vec3 tent(vec2 q, out float fold) {
    float a = q.x * TAU, s = q.y;
    float wall = sat(s / .52), roof = sat((s - .52) / .48);
    float r = mix(12.5, .25, roof * roof * (1.6 - .6 * roof)), y = wall * 7.6 + 3.9 * sin(roof * PI * .5);
    float w = a + .035 * sin(a * 5.) + .012 * sin(s * 9. + a * 3.), sway = .05 * sin(flow * .3 + a * 2.);
    fold = sin(w * 44. + sway * 4.) * .72 + sin(w * 88. + 1.3 + s * 2.) * .2 + .2 * sin(w * 23.);
    float depth = mix(.34, .05, roof) * (1. - .35 * smoothstep(.40, .56, s) * (1. - roof));
    r += fold * depth; y += roof * .18 * fold;
    y -= .55 * exp(-pow((s - .53) * 14., 2.)) * abs(sin(a * 8.));        // swagged pelmet
    return vec3(r * sin(a), y, r * cos(a));
}
void main() {
#ifdef FLOOR
    vec2 q = vec2[6](vec2(-1,-1), vec2(1,-1), vec2(1,1), vec2(-1,-1), vec2(1,1), vec2(-1,1))[gl_VertexID];
    v_pos = vec3(q.x * 14., 0., q.y * 14.); v_n = vec3(0, 1, 0); v_fold = 0.;
    gl_Position = g_viewproj * vec4(v_pos, 1.);
#else
    float f; const float e = .0004;
    v_pos = tent(in_pos.xy, v_fold);
    vec3 dx = tent(in_pos.xy + vec2(e, 0.), f) - v_pos, dy = tent(in_pos.xy + vec2(0., e * 6.), f) - v_pos;
    v_n = normalize(cross(dy, dx));
    gl_Position = project(v_pos);
#endif
}
