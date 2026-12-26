#include "common/noise.glsl"
// Glitter hanging in the air around the crystal, pushed out by the burst.
uniform float u_burst, u_flash;
out vec3 v_c;
void main() {
    float i = float(gl_VertexID);
    vec3 h = hash31(i + 5.), q = hash31(i * 1.7 + 90.);
    float a = h.x * TAU + flow * (.03 + .08 * h.y), r = mix(1.4, 5.5, sqrt(q.x)) * (1. + .35 * u_burst);
    vec3 p = vec3(cos(a) * r, (h.z - .5) * 5. + .4 * sin(flow * .3 + i), sin(a) * r);
    gl_Position = g_viewproj * vec4(p, 1.);
    float tw = pow(.5 + .5 * sin(time * (1. + 3. * q.y) + i), 6.);
    v_c = mix(pal(q.z), g_pal[4].rgb, .3) * (tw * (.5 + 2.5 * hat) + .25 + 2. * u_flash) * 2.2;
    float s = (.012 + .02 * q.z * q.z) * g_proj[1][1] * g_res.y / gl_Position.w;
    gl_PointSize = max(s, 2.); v_c *= min(1., s * s / 4.);
}
