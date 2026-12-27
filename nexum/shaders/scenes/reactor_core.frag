#include "common/noise.glsl"
#include "scenes/reactor_common.glsl"
in vec3 v_lp, v_pos; out vec4 o;
void main() {
    vec3 n = normalize(v_lp), V = normalize(g_cam_pos.xyz - v_pos);
    float t = flow * .7;
    vec3 w = vec3(noise(n * 2.2 + t), noise(n * 2.2 - t + 9.), noise(n * 2.2 + 17.));
    float fil = 1. - abs(noise(n * 4. + w * 1.6 + t * .6)) * 2.2;            // filaments
    float fine = 1. - abs(noise(n * 11. + w * 3. - t)) * 2.;
    float heat = sat(pow(sat(fil), 3.) * .8 + pow(sat(fine), 3.) * .35);
    float mu = abs(dot(normalize(v_pos), V));
    vec3 deep = mix(g_pal[1].rgb, g_pal[2].rgb, .3), hot = mix(g_pal[2].rgb, g_pal[3].rgb, .5);
    vec3 c = mix(deep * 2., hot * 5., heat) + g_pal[4].rgb * 5. * smoothstep(.6, 1., heat);
    c += hotColor() * 3. * pow(1. - mu, 2.);
    o = vec4(c * (.75 + .8 * corePower()), 1.);
}
