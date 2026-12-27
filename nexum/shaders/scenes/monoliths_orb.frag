#include "common/noise.glsl"
#include "scenes/monoliths_light.glsl"
in vec3 v_n, v_pos; out vec4 o;
void main() {
    vec3 n = normalize(v_n), V = normalize(g_cam_pos.xyz - v_pos); float mu = dot(n, V);
    float swirl = fbm(n * 2.2 + vec3(0., flow * .5, 0.) + noise(n * 3. + flow * .3), 3);
    vec3 c = mix(g_pal[1].rgb, g_pal[4].rgb, smoothstep(.1, 1., mu) * .55 + swirl * .5);
    o = vec4(max(c, 0.) * (2.2 + 1.8 * u_kick + 1.5 * buildup), 1.);
}
