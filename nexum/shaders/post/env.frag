// Builds the reflection environment: a dark room with big soft light sources.
#include "common/noise.glsl"
in vec2 v_uv; out vec4 o;
uniform int u_style;      // 0 studio, 1 neon, 2 horizon, 3 void
uniform float u_spin;
float softbox(vec3 d, vec3 c, vec3 up, vec2 size, float soft) {
    c = normalize(c);
    vec3 x = normalize(cross(up, c)), y = cross(c, x);
    float z = dot(d, c); if (z <= 0.) return 0.;
    vec2 p = abs(vec2(dot(d, x), dot(d, y)) / z) - size;
    return smoothstep(soft, -soft, max(p.x, p.y));
}
void main() {
    float a = (v_uv.x - .5) * TAU + u_spin, b = v_uv.y * PI;
    vec3 d = vec3(sin(b) * sin(a), cos(b), sin(b) * cos(a));
    vec3 up = vec3(0, 1, 0), c = g_pal[0].rgb * .6 + .004;
    float pulse = .8 + .5 * bass + .8 * kick;
    if (u_style == 0) {
        c += mix(g_pal[1].rgb, g_pal[2].rgb, .5) * .06 * (1. - abs(d.y));
        c += g_pal[4].rgb * 9. * softbox(d, vec3(.2, 1., .15), vec3(0, 0, 1), vec2(.75, .28), .05);
        c += g_pal[4].rgb * 3.2 * softbox(d, vec3(-1., .25, .55), up, vec2(.16, .85), .04);
        c += g_pal[1].rgb * 6. * pulse * softbox(d, vec3(1., .1, -.35), up, vec2(.3, .75), .08);
        c += g_pal[2].rgb * 5. * pulse * softbox(d, vec3(-.6, .0, -1.), up, vec2(.5, .3), .1);
        c += g_pal[3].rgb * 1.6 * softbox(d, vec3(.7, -.5, .8), up, vec2(.45, .07), .03);
    } else if (u_style == 1) {
        for (int i = 0; i < 7; i++) {
            float k = float(i), aa = k * TAU / 7. + .3;
            vec3 dir = vec3(sin(aa), .45 * sin(k * 2.7), cos(aa));
            vec3 col = i % 3 == 0 ? g_pal[1].rgb : (i % 3 == 1 ? g_pal[2].rgb : g_pal[3].rgb);
            c += col * (6. + 6. * spec(k / 7.)) * softbox(d, dir, normalize(vec3(sin(k * 4.), 1., 0.)), vec2(.035, 1.1), .02);
        }
        c += g_pal[4].rgb * 5. * softbox(d, vec3(0, 1, 0), vec3(0, 0, 1), vec2(.9, .05), .03);
    } else if (u_style == 2) {
        float h = exp(-abs(d.y) * 7.);
        c += mix(g_pal[1].rgb, g_pal[2].rgb, sat(d.y * 2.5 + .4)) * h * 1.8 * pulse;
        c += g_pal[1].rgb * .25 * sat(d.y);
        c += g_pal[4].rgb * 26. * smoothstep(.985, .995, dot(d, normalize(vec3(.35, .22, -1.))));
        c += g_pal[3].rgb * 1.4 * pow(sat(dot(d, normalize(vec3(.35, .22, -1.)))), 12.);
    } else {
        c += g_pal[1].rgb * .5 * pow(sat(d.y * .5 + .5), 3.);
        c += g_pal[2].rgb * 4. * pulse * softbox(d, vec3(.9, .4, -.8), up, vec2(.12, .9), .06);
        c += g_pal[4].rgb * 4. * softbox(d, vec3(-.8, .7, .5), up, vec2(.1, .8), .05);
    }
    o = vec4(c, 1.);
}
