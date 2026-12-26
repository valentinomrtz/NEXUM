#include "scenes/mirrorball_common.glsl"
#include "common/pbr.glsl"
in vec3 v_pos, v_n; flat in float v_k; out vec4 o;
void main() {
    if (u_flip < 0. && v_pos.y < 0.) discard;
    vec3 N = normalize(v_n), V = normalize(eye() - v_pos);
    if (v_k < 0.) { o = vec4(envLight(N, V, vec3(.8), 1., .22, 1.), 1.); return; }
    vec3 c = vec3(.01);
    if (v_k < .5) {                               // heart of liquid light, revealed by the shatter
        float n = texture(u_smoke, N * .22 + .12 * texture(u_smoke, N * .3 - flow * .02).r + vec3(0., flow * .04, 0.)).r;
        n = smoothstep(.36, .66, n);
        vec3 hot = mix(mix(g_pal[1].rgb, g_pal[2].rgb, n), g_pal[4].rgb, n * n * .6);
        c += hot * sat(u_burst.x * 1.6) * (1.6 + 1.6 * kick) * (.35 + 2.2 * n) * mix(1.6, .8, sat(dot(N, V)));
    }
    o = vec4(c, 1.);
}
