#include "common/noise.glsl"
uniform float u_open, u_width, u_ripple, u_inner, u_veins, u_pollen, u_drop_age, u_hot;
uniform vec3 u_ages;                        // seconds since the last three kicks
uniform vec4 u_count;                       // petals, sepals, filaments, loose petals
const float GOLDEN = 2.39996323;
// Ring of movement that every kick sends from the heart (k = 0) to the outer petals (k = 1).
float ripple(float k) {
    float w = 0.;
    for (int i = 0; i < 3; i++) { float s = (k * 1.05 - u_ages[i] * 1.9 + .12) / .17; w += exp(-s * s) * exp(-u_ages[i] * 1.1); }
    return w * u_ripple;
}
mat3 turn(vec3 k, float a) {
    float c = cos(a), s = sin(a), t = 1. - c;
    return mat3(t*k.x*k.x+c, t*k.x*k.y+s*k.z, t*k.x*k.z-s*k.y, t*k.x*k.y-s*k.z, t*k.y*k.y+c, t*k.y*k.z+s*k.x, t*k.x*k.z+s*k.y, t*k.y*k.z-s*k.x, t*k.z*k.z+c);
}
// Point on petal `id`: u across -1..1, v base 0 .. tip 1. The mid line is an arc whose lean and bend depend on how open it is.
vec3 petal(float id, float u, float v, float rp) {
    bool sepal = id >= u_count.x;
    float rnd = hash11(id * 1.7 + 3.), r2 = hash11(id * 3.1 + 8.);
    float k = sepal ? 1.06 : pow((id + .5) / u_count.x, .85);              // 0 heart .. 1 outside
    float th = sepal ? (id - u_count.x) * TAU / u_count.y + rnd * .2 : id * GOLDEN + (rnd - .5) * .10;
    float o = clamp(u_open * 1.35 - (1. - k) * .32, -.15, 1.6);
    float o1 = min(o, 1.), over = max(o - 1., 0.);
    float len = mix(.50, 2.55, k) * (.92 + .16 * rnd) * (1. + .10 * over);
    float wid = len * mix(.21, .20, k) * mix(.62, 1.35, u_width);
    float a = mix(mix(.05, 1.02, k), mix(.10, 1.50, k), o1) + over * .20 * k + (r2 - .5) * .10;
    float bend = mix(mix(-.7, -1.75, k), mix(-.10, -.62, k), o1) + over * .42 * k;
    if (sepal) { len *= 1.02; wid *= .8; a += .28; bend += .55; }
    a += rp * .34 - .10 * rp * v + .05 * noise(vec3(th, k * 3., flow * .25)) * (1. + u_hot);
    bend += rp * .5 + .20 * noise(vec3(th * 2., flow * .2, k));
    bend = abs(bend) < .02 ? .02 : bend;
    vec3 er = vec3(sin(th), 0., cos(th)), es = vec3(cos(th), 0., -sin(th)), ey = vec3(0., 1., 0.);
    float av = a + bend * v;
    vec2 c = len * vec2(cos(a) - cos(av), sin(av) - sin(a)) / bend;        // arc length parametrised circle: x out, y up
    vec3 t = er * sin(av) + ey * cos(av), n = ey * sin(av) - er * cos(av);
    float w = wid * pow(v + .012, .62) * pow(max(1. - pow(v, 3.), 0.), .72) * 1.65;           // waisted base, soft pointed tip
    float cup = mix(1.25, .75, o1) * (1. - .4 * v);
    float ruffle = (sin(v * 15. + rnd * 20. + u * 2.) + .6 * sin(v * 31. + r2 * 9. - flow * .4)) * u * u * smoothstep(.25, .9, v) * .055 * wid;
    vec3 p = er * (.07 + .34 * sqrt(k)) + ey * (.16 - .34 * k);
    p += er * c.x + ey * c.y + es * w * sin(cup * u) / cup + n * (w * (1. - cos(cup * u)) / cup + ruffle - .05 * w * exp(-u * u * 60.));
    return p + n * smoothstep(.86, 1., v) * .05 * len * (r2 - .3);
}
