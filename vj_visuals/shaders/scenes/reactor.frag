#include "common/noise.glsl"
#include "common/pbr.glsl"
#include "common/shadow.glsl"
#include "scenes/reactor_common.glsl"
in vec3 v_pos, v_n, v_lp, v_ln; in vec2 v_id; out vec4 o;
uniform mat4 u_model;
uniform int u_part;
uniform vec4 u_ring;
// Dark groove along the cell borders of a panel layout; x = line, y = cell id
vec2 panels(vec2 p, float w) {
    float col = floor(p.x), n = 1. + floor(hash11(col * 3.7) * 2.5);
    vec2 q = vec2(p.x, p.y / n + hash11(col) * 7.), f = fract(q), e = min(f, 1. - f) * vec2(1., n);
    float aa = max(fwidth(p.x) , fwidth(p.y)) * .8;
    return vec2(1. - smoothstep(w, w + aa + .01, min(e.x, e.y)), hash12(floor(q)));
}
vec3 stripColor(float turn, float k) {
    float m = abs(fract(turn + u_ring.w * .13) * 2. - 1.);
    float s = spec(.04 + m * .9);
    float chase = pow(.5 + .5 * cos(TAU * (turn * 4. - flow * (.35 + .1 * u_ring.w))), 6.);
    return pal(fract(.15 * u_ring.w + m * .35)) * (.35 + 3.6 * s * s + 2.2 * chase * (.3 + energy) + 1.2 * kick * k) * (.3 + 1.7 * u_lights);
}
void main() {
    int mat = int(floor(v_id.x)); float ao = (fract(v_id.x) - .02) / .96;
    vec3 N = normalize(v_n), V = normalize(g_cam_pos.xyz - v_pos), L = u_light;
    if (dot(N, V) < 0.) N = -N;
    bool shell = u_part == 2;
    float r = length(v_lp.xy), turn = shell ? atan(v_lp.x, v_lp.z) / TAU : atan(v_lp.y, v_lp.x) / TAU;
    vec3 T = normalize(mat3(u_model) * (shell ? vec3(v_lp.z, 0., -v_lp.x) : vec3(-v_lp.y, v_lp.x, 0.)) + 1e-5);
    vec3 B = normalize(cross(N, T) + 1e-5);
    // Surface coordinates: along the ring, across it
    vec2 s = shell ? vec2(turn * TAU, asin(clamp(v_lp.y, -1., 1.))) * 1.0 : vec2(turn * TAU * u_ring.x, abs(v_ln.z) > .5 ? r : v_lp.z);
    // Slightly domed plates: flat metal reflects one single colour and looks dead
    if (!shell && abs(v_ln.z) > .5) {
        float id = hash12(vec2(floor(fract(v_id.y) * 200.), u_ring.w));
        N = normalize(N - normalize(mat3(u_model) * vec3(v_lp.xy, 0.)) * (.16 - .34 * (r - u_ring.x) / u_ring.y) + T * (id - .5) * .22);
    }

    vec3 alb; float metal = 1., rough; float brush = 0.;
    float scratch = mat < 3 ? noise(vec3(s.x * 4., s.y * 130., u_ring.w)) : 0.;
    float grime = fbm(vec3(s * 2.6, u_ring.w * 5.), 2);
    if (mat == 0) { alb = mix(vec3(.10), g_pal[1].rgb, .08); rough = .42 + .25 * grime; brush = .5; }
    else if (mat == 1) { alb = vec3(.62, .64, .67); rough = .24 + .12 * grime; brush = 1.; }
    else if (mat == 2) { alb = mix(mix(g_pal[2].rgb, g_pal[3].rgb, .4), vec3(.7), .25); rough = .27 + .1 * grime; brush = 1.; }
    else if (mat == 4) { alb = vec3(.03); metal = 0.; rough = .5; }
    else { alb = mix(vec3(.30), g_pal[4].rgb * .34, .5); metal = 0.; rough = .34 + .12 * grime;
        if (hash12(vec2(floor(fract(v_id.y) * 200.), u_ring.w + 5.)) > .55 && !shell) { alb *= .28; metal = .6; } }
    if (shell && mat != 3) alb *= .55;
    if (mat == 5 || mat == 0) {
        vec2 pl = panels(s * (shell ? vec2(7., 9.) : vec2(2.6, 7.)) + u_ring.w * 3.1, .014);
        alb *= mix(1., .82 + .3 * pl.y, mat == 5 ? .5 : 1.);
        rough += (pl.y - .5) * .15;
        alb *= 1. - .75 * pl.x; ao *= 1. - .4 * pl.x;
        alb *= 1. - .25 * smoothstep(.1, .5, grime);
    }
    N = normalize(N + B * scratch * .06 * brush);

    // Image light; brushed metal smears the reflection across the brushing direction
    vec3 c;
    if (brush > .4) c = .5 * (envLight(normalize(N + B * .15), V, alb, metal, rough, ao) + envLight(normalize(N - B * .15), V, alb, metal, rough, ao));
    else c = envLight(N, V, alb, metal, rough, ao);
    if (mat == 5) c += sampleEnv(reflect(-V, N), .08) * (.04 + .8 * fresnel(N, V, 5.)) * ao;      // clear coat
    float sh = dot(N, L) > 0. ? shadowPCF(v_pos, N, 5.) : 0.;
    c += directLight(N, V, L, mix(g_pal[4].rgb, vec3(1.), .3) * 2.4 * sh, alb, metal, rough) * ao;
    c += directLight(N, V, normalize(vec3(.8, -.25, -.7)), g_pal[3].rgb * 5., alb, metal, max(rough, .3)) * ao;

    // The core, seen through the gaps of the shell (slits of light sweep over the rings)
    vec3 toC = -v_pos; float d2 = dot(toC, toC); vec3 Lc = toC / sqrt(d2);
    float gap = shell ? 1. : .12 + .88 * shellGap(normalize(mat3(u_core_inv) * v_pos));
    vec3 hot = hotColor() * corePower();
    c += directLight(N, V, Lc, hot * (shell ? 7. : 40.) * gap / (d2 + .15), mix(alb, vec3(.5), .3), metal * .7, max(rough, .35));
    if (shell) c += hot * .9 * pow(1. - abs(dot(N, V)), 3.) * sat(-dot(N, normalize(v_pos)) + .5);

    // Light strips and the light they spill on their surroundings
    if (mat == 3) {
        float cell = smoothstep(.04, .10, abs(fract(s.x * 14.) - .5));
        c = c * .2 + stripColor(turn, 1.) * (shell ? .8 + 2. * u_kick : 1.) * (.55 + .45 * cell) * 1.5;
    } else if (!shell) {
        float dz = abs(abs(v_lp.z) - u_ring.z * .95), dr = abs(r - (u_ring.x - u_ring.y * .76));
        float spill = exp(-(dz * dz + dr * dr) * 160.) * (u_part == 0 ? 1. : 0.);
        if (u_part == 1) spill = exp(-pow(v_lp.z / u_ring.z * 2.5, 2.)) * .5;
        c += stripColor(turn, 1.) * spill * (alb + .05) * .7;
    }
    // Depth haze in the core's colour keeps the far side of the rings behind the near one
    float far = smoothstep(-1., 5., length(v_pos - g_cam_pos.xyz) - length(g_cam_pos.xyz));
    c = mix(c, hotColor() * .10 + g_pal[0].rgb, far * .5);
    o = vec4(c, 1.);
}
