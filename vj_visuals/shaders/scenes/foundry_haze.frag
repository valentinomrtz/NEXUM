#include "scenes/foundry_common.glsl"
#include "common/shadow.glsl"
#include "scenes/bunker_haze.glsl"
in vec2 v_uv; out vec4 o;
uniform sampler3D u_smoke;
void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    float dist = sceneDist(v_uv, ro), end = min(dist, 34.);
    const int N = 34;
    vec3 acc = vec3(0.), key = mix(g_pal[4].rgb, g_pal[3].rgb, .25) * u_key, hot = mix(g_pal[1].rgb, g_pal[2].rgb, .3);
    float jit = bayer4(gl_FragCoord.xy), trans = 1., dt = end / float(N), kp = phaseHG(dot(rd, u_light_dir), .45);
    vec3 bp[4], bd[4]; for (int i = 0; i < 4; i++) beacon(i, bp[i], bd[i]);
    for (int i = 0; i < N; i++) {
        vec3 p = ro + rd * (float(i) + jit) * dt;
        float s1 = texture(u_smoke, p * .045 + vec3(.004, -.018, .01) * flow).r, s2 = texture(u_smoke, p * .14 + vec3(.01, -.04, 0.) * flow).r;
        float dens = (.12 + 2.6 * pow(s1 * .6 + s2 * .45, 3.2)) * (.15 + 1.5 * u_amt.z);
        vec4 c = u_shadow_mat * vec4(p, 1.); vec3 q = c.xyz * .5 + .5;
        float lit = all(greaterThan(q, vec3(0.))) && all(lessThan(q, vec3(1.))) ? texture(u_shadow, q - vec3(0., 0., .001)) : 0.;
        vec3 li = key * lit * kp * 1.8;
        for (int j = 0; j < PRESSES; j++) {
            vec3 L = u_lights[j].xyz - p; float d2 = dot(L, L);
            li += hot * u_lights[j].w * .07 / (d2 + .7);
        }
        for (int j = 0; j < 4; j++) {
            vec3 L = p - bp[j]; float d = length(L);
            li += g_pal[3].rgb * u_amt.w * smoothstep(.955, .995, dot(L / d, bd[j])) * 9. / (d * d * .08 + 1.);
        }
        float fz = p.z + 24., fr = length(p.xy - vec2(0., 8.5));
        li += hot * (.3 + u_amt.y) * (1. + bass + 1.5 * u_sway.w + 2. * u_sway.z) * 1.1 / (fz * fz * .16 + fr * fr * .05 + 3.);
        float ext = dens * dt * .05;
        acc += trans * li * dens * dt * .085; trans *= exp(-ext);
    }
    o = vec4(acc, dist);
}
