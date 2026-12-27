#include "common/noise.glsl"
#include "scenes/reactor_common.glsl"
in vec2 v_uv; out vec4 o;
void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    // Distance from the view ray to the core drives a big soft glow
    float d = length(cross(rd, -ro));
    float smoke = fbm(rd * 2.4 + vec3(0., flow * .03, 0.), 3) * .5 + .5;
    vec3 c = g_pal[0].rgb + mix(g_pal[1].rgb, g_pal[3].rgb, sat(d * .12)) * (.012 + .07 * smoke * smoke);
    c += hotColor() * exp(-d * .8) * (.15 + .2 * corePower()) * (.6 + .7 * smoke);
    // Huge dim dial behind the machine
    vec3 bz = normalize(ro); vec3 bx = normalize(cross(vec3(0, 1, 0), bz)), by = cross(bz, bx);
    vec3 hp = ro + rd * ((-5. - dot(ro, bz)) / dot(rd, bz)); vec2 p = vec2(dot(hp, bx), dot(hp, by));
    float r = length(p), a = atan(p.y, p.x) / TAU, aa = fwidth(r);
    for (int i = 0; i < 3; i++) {
        float R = 6.4 + float(i) * 1.5, tr = a + flow * .01 * (float(i) - 1.4);
        float n = 180. + 60. * float(i), tick = smoothstep(.28, .2, abs(fract(tr * n) - .5));
        float len = .12 + .75 * spec(.05 + .9 * abs(fract(tr * 2.) * 2. - 1.));
        float band = smoothstep(aa, 0., R - r) * smoothstep(aa, 0., r - R - len);
        c += pal(.25 * float(i) + .1) * tick * band * .10 * (.5 + energy);
    }
    o = vec4(c, 1.);
}
