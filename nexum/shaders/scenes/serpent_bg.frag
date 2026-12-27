#include "scenes/serpent_common.glsl"
in vec2 v_uv; out vec4 o;
void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    float n = fbm(rd * 2.2 + vec3(0., -flow * .03, flow * .05), 4), m = fbm(rd * 4.5 + n * 1.5 + flow * .06, 3);
    vec3 c = g_pal[0].rgb * .7;
    c += g_pal[1].rgb * smoothstep(-.15, .6, n) * (.16 + .10 * bass);
    c += g_pal[2].rgb * smoothstep(.0, .6, m) * smoothstep(.3, -.5, rd.y) * .22 * (1. + .8 * u_hot);
    // a pool of light behind the coils, shafts from above
    vec2 q = (v_uv - .5) * vec2(resolution.x / resolution.y, 1.);
    c += mix(g_pal[1].rgb, g_pal[2].rgb, .35) * exp(-dot(q, q) * 4.5) * (.16 + .22 * u_hot + .25 * kick);
    float az = atan(rd.x, rd.z);
    float shaft = pow(sat(.5 + .8 * noise(vec3(az * 3.5, flow * .12, rd.y * .5))), 4.) * smoothstep(-.7, .6, rd.y);
    c += g_pal[2].rgb * shaft * (.25 + .6 * drop);
    o = vec4(c, 1.);
}
