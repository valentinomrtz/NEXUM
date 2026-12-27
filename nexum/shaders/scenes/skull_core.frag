#include "scenes/skull_common.glsl"
in vec3 v_n, v_p; in float v_h; out vec4 o;
void main() {
    float nv = max(dot(normalize(v_n), normalize(g_cam_pos.xyz - v_p)), 0.);
    float t = sat(.5 + v_h * 1.6);
    vec3 c = mix(g_pal[1].rgb, g_pal[4].rgb, smoothstep(.55, 1., t) * .7) * (.12 + 3. * t * t * t) * (.25 + 1.1 * nv);
    o = vec4(c * (.9 + .5 * drop + .6 * kick), 1.);
}
