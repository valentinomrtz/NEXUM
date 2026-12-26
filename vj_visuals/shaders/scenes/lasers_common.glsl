#include "common/noise.glsl"
uniform sampler3D u_smoke;
uniform vec4 u_form;     // previous formation, current formation, morph 0..1, burst reach 0..1
uniform vec4 u_ctl;      // scan phase, converge 0..1, spread, haze
uniform vec4 u_amt;      // beams, sheets, heads, level
uniform vec3 u_crystal;
uniform float u_burst, u_flip;
vec4 project(vec3 p) { if (u_flip < 0.) p.y = -p.y; return g_viewproj * vec4(p, 1.); }
vec3 eye() { return vec3(g_cam_pos.x, g_cam_pos.y * u_flip, g_cam_pos.z); }    // the eye in unmirrored world space
// What the haze looks like at p: rolling, high contrast wisps.
float hazeAt(vec3 p) {
    float a = texture(u_smoke, p * .035 + vec3(.010, -.006, .018) * flow).r;
    float b = texture(u_smoke, p * .11 + vec3(-.02, -.015, .03) * flow).r;
    return mix(1., .12 + 3.2 * pow(a * .6 + b * .5, 2.6), .35 + .65 * u_ctl.w);
}
float phaseHG(float c, float g) { float g2 = g * g; return (1. - g2) / pow(1. + g2 - 2. * g * c, 1.5); }
