#include "scenes/bloom_common.glsl"
in vec2 v_uv; out vec4 o;
void main() {
    vec2 q = (v_uv - .5) * vec2(resolution.x / resolution.y, 1.) * 2.;
    float a = flow * .05;
    float n = fbm(vec3(rot(a) * q * .7, flow * .06), 4), m = fbm(vec3(rot(-a) * q * 1.3 + 7., flow * .08), 3);
    vec3 c = g_pal[0].rgb;
    c += g_pal[1].rgb * smoothstep(-.35, .6, n) * .10;
    c += g_pal[2].rgb * smoothstep(-.1, .7, m) * .04;
    c += g_pal[3].rgb * smoothstep(-.1, .7, m - n * 1.4) * .10;
    c += g_pal[1].rgb * exp(-dot(q, q) * .9) * (.05 + .10 * u_hot + .12 * kick);
    // out-of-focus lights
    for (int i = 0; i < 14; i++) {
        vec3 h = hash31(float(i) * 3.7 + 1.), h2 = hash31(float(i) * 9.1 + 4.);
        vec2 s = (h.xy * 2. - 1.) * vec2(2.1, 1.25) + .16 * vec2(sin(flow * .13 + h.z * 9.), cos(flow * .11 + h2.x * 9.));
        float r = mix(.07, .24, h2.y), d = length(q - s);
        float disc = smoothstep(r, r * .90, d) * (.55 + .45 * smoothstep(r * .6, r, d));
        c += palCycle(h.z) * disc * (.035 + .10 * spec(h2.z) * u_hot);
    }
    c *= mix(1., .35, sat(dot(q, q) * .22));
    o = vec4(c, 1.);
}
