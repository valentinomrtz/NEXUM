#include "scenes/corridor_common.glsl"
// Specks of dust that stretch into warp lines with speed
out vec2 v_uv; out vec3 v_c;
void main() {
    float id = float(gl_InstanceID); vec3 h = hash31(id * 1.31 + .7);
    float a = h.x * TAU, r = mix(.9, 5., sqrt(h.y)), span = 150.;
    float d = span * fract(h.z - (u_dist / u_wrap) * floor(u_wrap / span * (1. + h.x)));
    vec2 v = vec2(gl_VertexID % 2, gl_VertexID / 2);
    float len = .25 + 30. * u_warp * (.4 + h.x) * u_streaks * 1.6;
    vec3 c = vec3(cos(a), sin(a) * .8, 0.) * r; c.y = max(c.y, DECK + .3);
    vec3 p0 = bend(vec3(c.xy, -d)), p1 = bend(vec3(c.xy, -d - len));
    vec3 p = mix(p0, p1, v.y), side = normalize(cross(p1 - p0, p - g_cam_pos.xyz));
    p += side * (v.x - .5) * (.03 + .05 * u_warp + .002 * d);
    v_uv = v;
    v_c = pal(h.y) * smoothstep(1., 8., d) * smoothstep(span, span * .5, d) * (.25 + .8 * hat + 9. * u_warp) * u_streaks * 2.;
    gl_Position = g_viewproj * vec4(p, 1.);
}
