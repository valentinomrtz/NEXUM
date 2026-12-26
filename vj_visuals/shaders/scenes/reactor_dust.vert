#include "common/noise.glsl"
#include "scenes/reactor_common.glsl"
// Embers drifting outwards from the core
out vec3 v_c;
void main() {
    float id = float(gl_VertexID); vec3 h = hash31(id * 1.7 + .3), d = normalize(hash31(id + 71.) * 2. - 1.);
    float life = fract(h.x + flow * (.03 + .05 * h.y));
    vec3 p = d * mix(.9, 6.5, life) + .35 * vec3(sin(flow * .3 + h.z * 40.), cos(flow * .24 + h.x * 40.), sin(flow * .2 + h.y * 40.));
    vec4 q = g_viewproj * vec4(p, 1.);
    gl_Position = q;
    gl_PointSize = clamp(g_res.y * (.004 + .012 * h.z * h.z) * 6. / q.w, 1., 24.);
    float tw = .4 + .6 * sin(time * (1. + 3. * h.y) + h.x * 50.);
    v_c = mix(g_pal[2].rgb, g_pal[4].rgb, h.y * .5) * sin(life * PI) * (.15 + 1.1 * hat * step(.6, h.x) + tw * .3) * (.5 + energy);
}
