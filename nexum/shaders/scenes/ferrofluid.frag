#include "scenes/ferrofluid_common.glsl"
#include "scenes/ferrofluid_surface.glsl"
centroid in vec3 v_dir, v_pos; flat in vec4 v_shape; out vec4 o;
uniform float u_mirror;
float panel(vec3 r, vec3 c, vec3 up, vec2 size, float soft) {
    c = normalize(c); vec3 x = normalize(cross(up, c)), y = cross(c, x);
    float z = dot(r, c); if (z <= 0.) return 0.;
    vec2 p = abs(vec2(dot(r, x), dot(r, y)) / z) - size;
    return smoothstep(soft, -soft, max(p.x, p.y)) * (.55 + .45 * smoothstep(-size.y, size.y, dot(r, y) / z));
}
void main() {
    vec3 cam = g_cam_pos.xyz;
    if (u_mirror > .5) { cam.y = 2. * FLOOR_Y - cam.y; if (v_pos.y < FLOOR_Y) discard; }
    vec3 d = normalize(v_dir);
    vec4 s = surf(d, v_shape.w);
    vec3 N = normalize(d - s.xyz / s.w);
    float st = length(v_shape.xyz);
    if (st > 1e-4) { vec3 a = v_shape.xyz / st; float l = dot(N, a); N = normalize((N - a * l) * sqrt(1. + st) + a * l / (1. + st)); }
    vec3 V = normalize(cam - v_pos);
    N = normalize(N + V * max(.10 - dot(N, V), 0.));     // the exact normal can turn away before the mesh edge does
    float nv = max(dot(N, V), 0.);
    vec3 R = reflect(-V, N);

    // Occlusion: valleys (lower than their surroundings), and reflections that would hit a neighbour spike
    vec3 tx = normalize(cross(d, vec3(.31, .9, .2))), ty = cross(d, tx);
    float hc = spikeHeight(d), hm = 0.;
    for (int i = 0; i < 6; i++) { float a = float(i) * PI / 3.; hm += spikeHeight(normalize(d + (tx * cos(a) + ty * sin(a)) * .11)) / 6.; }
    float ao = sat(1. - max(hm - hc, 0.) * 5. * v_shape.w);
    float bumpy = smoothstep(.02, .15, max(hm, hc)) * v_shape.w;
    float hor = mix(1., smoothstep(-.45, .35, dot(R, d) + hc * .9 - hm * .5), bumpy) * mix(.25, 1., ao);

    // What the liquid mirrors: cove, floor, and three crisp studio panels
    vec3 refl = R.y > 0. ? cove(R) : mix(cove(vec3(R.x, -R.y, R.z)) * .45, cove(R), exp(R.y * 9.));
    refl += sampleEnv(R, .03) * .55;
    float top = panel(R, vec3(-.25, 1., .35), vec3(0, 0, 1), vec2(.55, .32), .012);
    float key = panel(R, vec3(-1., .55, .75), vec3(0, 1, 0), vec2(.13, .62), .012);
    float edge = panel(R, vec3(1., .25, .25), vec3(0, 1, 0), vec2(.09, .9), .012);
    vec3 lamp = g_pal[4].rgb * (top * 20. + key * 18.) + mix(g_pal[3].rgb, g_pal[4].rgb, .35) * edge * 17.;
    float F = .055 + .945 * pow(1. - max(nv, .12), 5.);   // capped: grazing sparkle breaks up MSAA edges
    vec3 film = thinFilm(nv, 330. + 260. * hc + 120. * noise(v_pos * 1.4 + flow * .1));
    film = mix(vec3(1.), film * 1.7, u_iris * .75 * (1. - .5 * nv));
    vec3 c = (refl * F + lamp * min(F, .22)) * hor * film;

    // Coloured rims from behind, and a trace of light scattered in the film
    vec3 r1 = directLight(N, V, normalize(vec3(-.9, .35, -.75)), g_pal[2].rgb * 9., vec3(.02), 0., .28);
    vec3 r2 = directLight(N, V, normalize(vec3(.95, -.1, -.6)), g_pal[3].rgb * 9. * (.7 + .8 * snare), vec3(.02), 0., .28);
    c += (r1 + r2) * hor * (.12 + .88 * pow(1. - nv, 2.));
    c += pal(sat(hc * 1.6)) * smoothstep(.12, .55, hc) * pow(nv, 2.) * .025 * ao * (.3 + highs + kick);
    o = vec4(c, 1.);
}
