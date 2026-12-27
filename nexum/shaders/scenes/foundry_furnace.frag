// The far wall: an open furnace mouth with convecting melt, seen through the gears.
#include "scenes/foundry_common.glsl"
in vec3 v_pos; out vec4 o;
uniform sampler3D u_smoke;
void main() {
    if (v_pos.y < 0.) discard;
    vec2 p = v_pos.xy - vec2(0., 8.5); float r = length(p);
    vec3 w = vec3(p * .05, flow * .012);
    float n = texture(u_smoke, w + .25 * (texture(u_smoke, w * 1.7 + vec3(0., -flow * .02, 0.)).r - .5)).r;
    float m = texture(u_smoke, vec3(p * .16 + vec2(0., -flow * .03), n)).r;
    float t = smoothstep(.36, .72, n * .6 + m * .45);
    float mouth = smoothstep(10.2, 9.8, r);
    float pw = (.35 + .9 * u_amt.y) * (.65 + .45 * bass + .7 * u_sway.w + .9 * u_sway.z);
    vec3 c = heatColor(t * .9) * (.12 + 2.6 * t * t) * mouth * pw * 1.3;
    c += g_pal[1].rgb * exp(-abs(r - 10.) * 1.6) * .8 * pw;
    c += g_pal[1].rgb * .05 * exp(-r * .10) * pw;
    o = vec4(c, 1.);
}
