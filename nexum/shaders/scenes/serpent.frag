#include "scenes/serpent_common.glsl"
#include "common/pbr.glsl"
#include "common/shadow.glsl"
uniform vec3 u_key;
uniform sampler2D u_ao;
in vec3 v_pos, v_n, v_t; in vec4 v_k; in vec2 v_x;
#ifdef HEAD
in vec3 v_rest, v_restn;
#endif
out vec4 o;

// Beetle shell: the hue runs through the palette with the viewing angle, thickness bands move along the body.
vec3 shell(float nv, float seed, float x) {
    float t = .55 * (1. - nv) + .16 * seed + x * 1.6 - flow * .03;
    vec3 c = palCycle(t);
    vec3 film = thinFilm(nv, 260. + 260. * seed + 120. * sin(x * 40. + flow * .4));
    c = mix(palCycle(x * 1.6 + .1) * .8, c * (.25 + 1.2 * film), u_irid);
    return c * mix(vec3(1.), c, .45);
}
void main() {
    vec3 V = normalize(g_cam_pos.xyz - v_pos), N = normalize(v_n);
    float x = v_x.x, metal = .85, rough = .27, cell = 1., glow = 0., ao = 1.;
    vec3 alb, emit = vec3(0.);
    float lit = inner(x);
    vec3 lcol = palCycle(x * 1.2 + .25 - flow * .02);
#ifdef HEAD
    float part = floor(v_k.x + .5), cav = v_k.z;
    ao = v_k.y;
    bool horn = part > 1.5 && part < 3.5, tongue = part > 4.5;
    vec3 q = v_rest * vec3(1., 1., .72);
    if (!horn && !tongue) {
        // fine scales: Voronoi cells, larger on the skull, tiny on the lips
        float fr = mix(34., 20., smoothstep(-.02, .12, v_rest.y));
        vec3 vo = voronoi(q * fr);
        cell = smoothstep(.0, .22, vo.y - vo.x);
        float dome = 1. - vo.x;
        vec3 g = dFdx(dome) * normalize(dFdx(v_pos)) + dFdy(dome) * normalize(dFdy(v_pos));
        N = normalize(N - g * .9 * smoothstep(1.2, .2, length(fwidth(q)) * fr));
        alb = shell(max(dot(N, V), 0.), vo.z, .02 + v_rest.z * .12) * mix(.25, 1., cell);
        alb = mix(alb, g_pal[4].rgb * .5, smoothstep(.55, .85, cav) * .35);
        // fire in the throat
        vec3 th = v_rest - vec3(0., -.075, .36);
        float mouth = exp(-dot(th * vec3(1.3, 1.8, .75), th * vec3(1.3, 1.8, .75)) * 160.) * step(abs(v_rest.x), .14);
        emit += mix(g_pal[2].rgb, g_pal[4].rgb, .3) * mouth * u_glow * (1.2 + 5. * u_jaw + 6. * smoothstep(0., .3, u_drop_age) * exp(-u_drop_age * .7));
    } else if (horn) {
        float tooth = step(v_rest.y, .06) * step(.38, v_rest.z);
        alb = mix(mix(g_pal[0].rgb + g_pal[1].rgb * .12, g_pal[4].rgb * .85, smoothstep(.0, -.7, v_rest.z - .1)), g_pal[4].rgb * .9, tooth);
        metal = .35; rough = .3;
    } else { alb = mix(g_pal[1].rgb, g_pal[3].rgb, .5) * .6; metal = 0.; rough = .25; }
#else
    ao = textureLod(u_ao, vec2(x, v_x.y / TAU + .5), 0.).r;
    float nv = max(dot(N, V), 0.);
#ifdef SKIN
    alb = g_pal[1].rgb * .05; metal = .2; rough = .5;
    glow = 1.;
#elif defined(SPINE)
    float h = v_k.x;
    alb = mix(shell(nv, v_k.y, x), g_pal[4].rgb, .5 * h);
    emit += lcol * pow(h, 1.5) * (.15 + 1.6 * lit + 1.6 * v_k.w) * u_glow;
    ao *= .45 + .55 * h;
#elif defined(PLATE)
    alb = mix(g_pal[4].rgb * .7, palCycle(x * 1.6 + .2), .72) * (.5 + .5 * smoothstep(0., .5, v_k.x));
    metal = .3; rough = .35;
    ao *= mix(.35, 1., smoothstep(.1, .7, v_k.x));
#else
    alb = shell(nv, v_k.y, x) * (.8 + .3 * v_k.y);
    alb = mix(alb, g_pal[4].rgb, .22 * smoothstep(.80, 1., v_k.x) + .12 * smoothstep(.2, .0, v_k.z));      // worn tips and keels
    ao *= mix(.10, 1., smoothstep(.2, .85, v_k.x));                                                      // under its neighbours
    glow = smoothstep(.75, .1, v_k.x);
#endif
    emit += lcol * glow * (.04 + 1.5 * lit * u_glow + 3.2 * v_k.w) * (.4 + u_glow);
#endif
    if (dot(N, V) < 0.) N = normalize(N - 1.02 * dot(N, V) * V);
    float sh = shadowPCF(v_pos, N, 4.);
    vec3 c = envLight(N, V, alb, metal, rough, ao) * mix(.4, 1., sh);
    c += directLight(N, V, u_key, mix(g_pal[4].rgb, g_pal[2].rgb, .25) * 5.5 * sh, alb, metal, max(rough, .25)) * ao;
    vec3 side = normalize(vec3(g_view[0].x, g_view[1].x, g_view[2].x));
    c += directLight(N, V, normalize(side + V * .1), g_pal[1].rgb * (2. + 2. * kick), alb, metal * .6, .35) * ao;
    c += directLight(N, V, normalize(-side - V * .3 + vec3(0., .3, 0.)), g_pal[2].rgb * 3., alb, metal * .6, .35) * ao;
    c += alb * ao * (g_pal[1].rgb * .15 + g_pal[2].rgb * .08);
    c += emit;
    float d = length(v_pos - g_cam_pos.xyz);
    c = mix(c, g_pal[1].rgb * .10 + g_pal[0].rgb, 1. - exp(-pow(max(d - 4., 0.) * .085, 2.)));
    o = vec4(max(c, 0.), 1.);
}
