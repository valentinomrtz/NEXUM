#include "scenes/bloom_common.glsl"
#include "common/pbr.glsl"
in vec3 v_n, v_pos, v_k; out vec4 o;
void main() {
    vec3 N = normalize(v_n), V = normalize(g_cam_pos.xyz - v_pos);
    float tip = smoothstep(.83, .88, v_k.x);
    vec3 stalk = mix(g_pal[3].rgb, g_pal[1].rgb, v_k.x) * (.10 + .75 * v_k.x * v_k.x);
    vec3 anther = mix(g_pal[3].rgb, g_pal[4].rgb, .35 + .4 * v_k.y);
    vec3 c = mix(stalk, anther * (.3 + 1.6 * v_k.z * v_k.z + .8 * kick), tip) * (.35 + .65 * max(dot(N, V), 0.));
    c += envLight(N, V, mix(stalk, anther, tip), 0., .3, .8) * .6;
    o = vec4(c, 1.);
}
