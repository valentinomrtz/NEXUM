#include "scenes/bloom_common.glsl"
#include "common/pbr.glsl"
in vec3 v_n, v_pos; in float v_d; out vec4 o;
void main() {
    vec3 N = normalize(v_n), V = normalize(g_cam_pos.xyz - v_pos);
    vec3 c = mix(g_pal[3].rgb, g_pal[1].rgb, smoothstep(.1, .7, v_d)) * (.35 + .5 * bass + .8 * kick + drop) * (.4 + .6 * max(dot(N, V), 0.));
    o = vec4(c + envLight(N, V, g_pal[3].rgb * .4, 0., .3, 1.) * .5, 1.);
}
