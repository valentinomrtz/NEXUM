#include "common/noise.glsl"
#define PRESSES 9
uniform vec4 u_lights[PRESSES];   // molten work on each anvil: position, intensity
uniform vec4 u_hit[6];            // recent impacts: age, seed, strength, all presses?
uniform vec4 u_amt;               // sparks, heat, smoke, beacons
uniform vec4 u_sway;              // flow, impact envelope, drop, build-up
uniform float u_since, u_key;
uniform vec3 u_light_dir;
uniform float u_flip;             // -1 while drawing the reflection in the floor
vec4 project(vec3 p) { if (u_flip < 0.) p.y = -p.y; return g_viewproj * vec4(p, 1.); }
vec3 eye() { return vec3(g_cam_pos.x, u_flip < 0. ? -g_cam_pos.y : g_cam_pos.y, g_cam_pos.z); }
vec3 heatColor(float t) { return mix(mix(g_pal[1].rgb, g_pal[2].rgb, smoothstep(.0, .6, t)), g_pal[4].rgb, smoothstep(.55, 1.2, t)); }
// Two pairs of rotating beacons under the crane rails.
void beacon(int i, out vec3 p, out vec3 d) {
    float s = float(i % 2) * 2. - 1., a = flow * 1.1 * s + float(i) * 1.7;
    p = vec3(s * 9.6, 11.2, i < 2 ? -3. : -15.);
    d = normalize(vec3(cos(a), -.55, sin(a)));
}
