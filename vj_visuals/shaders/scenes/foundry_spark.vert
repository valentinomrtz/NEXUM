// Sparks are stateless: position is a closed-form drag + gravity path from the age of the impact.
#include "scenes/foundry_common.glsl"
#define SLOTS 6
#define PER 1500
out vec2 v_q; flat out vec3 v_col;
vec3 path(vec3 p0, vec3 v0, float t, float k) {
    const float g = 9.8;
    float e = (1. - exp(-k * t)) / k;
    vec3 p = p0 + v0 * e; p.y += -g / k * t + g / k * e;
    if (p.y < 0.) { p.y = -p.y * .32; p.y = min(p.y, .8 / (1. + p.y)); }     // skitter along the floor
    return p;
}
void main() {
    int n = gl_InstanceID; vec2 q = vec2[6](vec2(0,-1), vec2(1,-1), vec2(1,1), vec2(0,-1), vec2(1,1), vec2(0,1))[gl_VertexID];
    vec3 h, j; float age, life, power, k; vec3 p0, v0; int id;
    if (n < SLOTS * PER) {
        vec4 ev = u_hit[n / PER];
        h = hash31(float(n) * 1.37 + ev.y); j = hash31(float(n) * 2.11 + ev.y + 50.);
        id = j.z < .34 ? 0 : 1 + int(hash11(float(n) * .77 + ev.y) * 7.999);
        life = .35 + 1.5 * h.z * h.z * min(ev.z, 1.6); age = ev.x; power = ev.z;
        if (id > 0 && u_lights[id].w < .9 && ev.w < .5) power = 0.;       // only presses that actually struck
        float big = id == 0 ? 1.45 : 1., a = h.x * TAU;
        vec2 dir = vec2(cos(a), sin(a));
        p0 = u_lights[id].xyz + vec3(dir.x * .75, .05, dir.y * .55) * (id == 0 ? 1.9 : 1.15);
        float sp = mix(3., 14., j.x * j.x) * sqrt(big) * power;
        v0 = vec3(dir.x, .12 + .9 * j.y * j.y + .55 * max(power - 1., 0.) * j.z, dir.y) * sp;
        power *= step(h.y, u_amt.x * 1.25);
        k = .9 + 1.4 * j.y;
    } else {                                  // continuous grinding shower: the only sparks left in a breakdown
        float i = float(n - SLOTS * PER), rate = .55 + .5 * hash11(i), ph = time * rate + hash11(i + 3.);
        h = hash31(i + 17. * mod(floor(ph), 61.)); j = hash31(i * 1.7 + 9. * mod(floor(ph), 53.));
        life = 1.6 / rate; age = fract(ph) * life; id = 0;
        float s = step(.5, h.z) * 2. - 1.;
        p0 = vec3(s * 5.2, 13.6, -8.5);
        v0 = vec3(-s * (1. + 3.5 * j.x), 1.5 * j.y - .5, 2. * (h.x - .5) * 1.6 + 1.2) * (1. + .8 * u_sway.w);
        power = step(h.y, u_amt.x * (.35 + 1.2 * u_sway.w)) * .8; k = .5;
    }
    float t = age / life;
    vec3 A = path(p0, v0, age, k), B = path(p0, v0, max(age - .035 - .025 * j.y, 0.), k);
    vec3 D = A - B, E = normalize(A - eye()), S = cross(normalize(D + vec3(0., 1e-4, 0.)), E);
    float w = max(.016, 1.1 * g_res.w * length(A - eye()));
    vec3 p = mix(B, A, q.x) + normalize(S) * q.y * w;
    v_q = q;
    v_col = heatColor(1.25 - 1.3 * t) * (1. - t) * (1. - t) * 11. * power * (.55 + .45 * sin(age * 50. + h.x * 60.));
    gl_Position = (t >= 1. || power <= 0. || age <= 0.) ? vec4(2., 2., 2., 1.) : project(p);
}
