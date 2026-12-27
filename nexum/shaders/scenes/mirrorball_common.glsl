#include "common/noise.glsl"
#define SATS 8
uniform vec4 u_ball[SATS];      // centre, radius of every ball; [0] is the hero
uniform float u_turn[SATS];
uniform vec4 u_hero;            // = u_ball[0]: drivers shrink arrays that are only read at a constant index
uniform float u_hero_turn;
uniform vec4 u_burst;           // shatter 0..1, seconds since, build-up charge, hat sparkle
uniform vec4 u_wave;            // flip wave latched on the previous / this beat, amount, kick presence
uniform vec4 u_amt;             // spots, shafts, ribbons, level
uniform float u_flip;
uniform sampler3D u_smoke;
vec4 project(vec3 p) { if (u_flip < 0.) p.y = -p.y; return g_viewproj * vec4(p, 1.); }
vec3 eye() { return vec3(g_cam_pos.x, u_flip < 0. ? -g_cam_pos.y : g_cam_pos.y, g_cam_pos.z); }
mat3 spin(float a) { float c = cos(a), s = sin(a); return mat3(c, 0., -s, 0., 1., 0., s, 0., c); }

// The same tessellation as tiles() in mirrorball.py, plus each mirror's hand-glued tilt.
float rowTiles(float r, float rows) { return max(1., floor(2. * rows * sin((r + .5) * PI / rows) + .5)); }
vec3 tileDir(vec2 rc, float rows, float tilt) {
    vec2 h = (hash22(rc + rows) - .5) * tilt;
    float th = (rc.x + .5) * PI / rows + h.x, ph = (rc.y + .5) / rowTiles(rc.x, rows) * TAU + h.y / max(sin((rc.x + .5) * PI / rows), .2);
    return vec3(sin(th) * sin(ph), cos(th), sin(th) * cos(ph));
}
vec2 tileAt(vec3 n, float rows) {
    float r = clamp(floor(acos(clamp(n.y, -1., 1.)) / PI * rows), 0., rows - 1.), c = rowTiles(r, rows);
    return vec2(r, floor(fract(atan(n.x, n.z) / TAU + 1.) * c));
}
// Four pin spots aimed at the ball.
const float BIG = 54., TILT = .035;
vec3 lampPos(int i) {
    float a = float(i) * TAU / 4. + .55 + .12 * sin(flow * .13 + float(i) * 2.);
    return vec3(9.5 * sin(a), i % 2 == 0 ? 9.2 : .9, 9.5 * cos(a));
}
vec3 lampColor(int i) {
    vec3 c = i == 0 ? mix(g_pal[4].rgb, g_pal[2].rgb, .35) : i == 1 ? g_pal[2].rgb : i == 2 ? g_pal[1].rgb : mix(g_pal[3].rgb, g_pal[4].rgb, .15);
    return c * (.75 + .5 * smoothstep(-.3, .6, sin(flow * .35 + float(i) * 1.57)));
}
// Light arriving at p after bouncing off the ball: find the mirror whose reflection of
// each lamp points at p, then measure p against the centre of that mirror's square image.
vec3 mirrorLight(vec3 p, float soft) {
    vec3 d = p - u_hero.xyz; float dist = length(d); d /= dist;
    mat3 M = spin(u_hero_turn); vec3 sum = vec3(0.);
    float size = (.023 + .05 * u_burst.x) * soft;
    for (int i = 0; i < 4; i++) {
        vec3 l = normalize(lampPos(i) - u_hero.xyz), n = normalize(l + d);
        vec2 rc = tileAt(n * M, BIG);                       // v * M = transpose(M) * v
        vec3 nc = M * tileDir(rc, BIG, TILT), dc = reflect(-l, nc);
        vec3 x = normalize(cross(vec3(0, 1, 0), dc)), y = cross(dc, x);
        vec2 q = abs(vec2(dot(d, x), dot(d, y))); float m = pow(pow(q.x, 4.) + pow(q.y, 4.), .25);
        float g = hash12(rc + 3.), glint = step(.42, g) * smoothstep(.05, .45, dot(nc, l)) * (.25 + 1.5 * g * g) + 1.8 * u_burst.w * step(.8, hash12(rc + 11. + floor(g_beat.z + .5)));
        sum += lampColor(i) * smoothstep(size, size * .55, m) * glint;
    }
    return sum * (1. - .75 * u_burst.x) * u_amt.x * u_amt.w * (1. + .8 * kick + 1.2 * u_burst.z);
}
