#include "scenes/horizon_common.glsl"
#include "common/pbr.glsl"
in vec3 v_pos, v_n; in float v_age, v_amp, v_x; out vec4 o;
float gridLine(vec2 p) { vec2 w = fwidth(p), g = abs(fract(p - .5) - .5) / max(w, 1e-5); return (1. - min(min(g.x, g.y), 1.)) * exp(-max(w.x, w.y) * 2.2); }
void main() {
    vec3 N = normalize(v_n);
    vec3 V = normalize(g_cam_pos.xyz - v_pos);
    vec3 alb = mix(vec3(.02), g_pal[1].rgb * .16, .5);
    vec3 c = envLight(N, V, alb, .55, .38, .9);
    c += directLight(N, V, SUN, mix(g_pal[2].rgb, g_pal[4].rgb, .4) * 5. * u_sun, alb, .55, .34);
    float g = gridLine(vec2(v_pos.x, v_pos.z - flow * 2.2) * 1.15);
    vec3 lc = mix(g_pal[1].rgb, g_pal[3].rgb, sat(v_pos.y * .35));
    c += lc * g * u_wire * (.7 + 5. * v_amp * v_amp + 1.2 * kick * exp(-v_age * 6.));
    c += pal(v_amp) * smoothstep(.55, 1., v_amp) * .9;
    float ring = length(v_pos.xz - vec2(0., 7.)), front = (1. - pow(drop, .45)) * 60.;
    c += mix(g_pal[2].rgb, g_pal[3].rgb, .3) * exp(-abs(ring - front) * 1.9) * drop * 3.2;
    vec3 rd = -V;
    float f = 1. - exp(-pow(length(v_pos - g_cam_pos.xyz) * .043 * (.5 + u_fog), 2.2));
    c = mix(c, skyColor(normalize(vec3(rd.x, max(rd.y, .005), rd.z))), f);
    o = vec4(c, 1.);
}
