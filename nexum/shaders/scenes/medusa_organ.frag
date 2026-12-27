#include "scenes/medusa_body.glsl"
in vec3 v_pos, v_n; in float v_h; out vec4 o;
void main() {
    vec3 V = normalize(g_cam_pos.xyz - v_pos); float nv = abs(dot(normalize(v_n), V));
    vec3 c = mix(g_pal[3].rgb, g_pal[4].rgb, .06 + .3 * bass) * (.22 + 2.4 * pow(1. - nv, 2.)) * (.55 + 1.1 * bass + .7 * kick) * u_glow * 2.4;
    float a = .10 + .35 * (1. - nv), cl = clearness(-(g_view * vec4(v_pos, 1.)).z);
    o = vec4(c * cl, a * cl);
}
