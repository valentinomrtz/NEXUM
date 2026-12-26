#include "scenes/serpent_common.glsl"
#include "common/pbr.glsl"
in vec3 v_l, v_n, v_pos; out vec4 o;
void main() {
    // iris looks outwards and forwards; slit pupil
    vec3 l = normalize(v_l), ax = normalize(vec3(.80, .10, .55)), y = normalize(vec3(0., 1., 0.) - ax * ax.y), x = cross(y, ax);
    vec2 p = vec2(dot(l, x), dot(l, y));
    float r = length(p), a = atan(p.y, p.x), front = step(0., dot(l, ax));
    float slit = smoothstep(.02, .07, abs(p.x) - .16 * sqrt(max(0., .5 - p.y * p.y)) * (1. - .5 * kick));
    float fib = .6 + .4 * noise(vec3(a * 6., r * 5., 1.));
    vec3 c = mix(g_pal[3].rgb, g_pal[2].rgb, smoothstep(.1, .75, r)) * fib * smoothstep(.85, .6, r) * (2.2 + 3. * kick + 3. * drop) * slit * front;
    vec3 N = normalize(v_n), V = normalize(g_cam_pos.xyz - v_pos);
    o = vec4(c + sampleEnv(reflect(-V, N), .02) * (.04 + .5 * fresnel(N, V, 4.)), 1.);
}
