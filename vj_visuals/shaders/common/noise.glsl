float hash11(float p) { p = fract(p * .1031); p *= p + 33.33; p *= p + p; return fract(p); }
float hash12(vec2 p) { vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float hash13(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
vec2  hash21(float p) { vec3 q = fract(vec3(p) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
vec2  hash22(vec2 p) { vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
vec3  hash31(float p) { vec3 q = fract(vec3(p) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.xxy + q.yzz) * q.zyx); }
vec3  hash33(vec3 p) { p = fract(p * vec3(.1031, .1030, .0973)); p += dot(p, p.yxz + 33.33); return fract((p.xxy + p.yxx) * p.zyx); }

// Gradient noise, -1..1
float noise(vec3 x) {
    vec3 i = floor(x), f = fract(x), u = f * f * f * (f * (f * 6. - 15.) + 10.);
    #define G(o) dot(hash33(i + o) * 2. - 1., f - o)
    return mix(mix(mix(G(vec3(0,0,0)), G(vec3(1,0,0)), u.x), mix(G(vec3(0,1,0)), G(vec3(1,1,0)), u.x), u.y),
               mix(mix(G(vec3(0,0,1)), G(vec3(1,0,1)), u.x), mix(G(vec3(0,1,1)), G(vec3(1,1,1)), u.x), u.y), u.z);
    #undef G
}
float noise(vec2 x) { return noise(vec3(x, 0.)); }
float fbm(vec3 p, int oct) {
    float a = .5, s = 0.;
    for (int i = 0; i < oct; i++) { s += a * noise(p); p = p * 2.03 + 17.1; a *= .5; }
    return s;
}
// Divergence-free flow for particles / smoke
vec3 curl(vec3 p) {
    const float e = .1;
    vec3 a = vec3(31.4, 17.7, -5.3), b = vec3(-9.1, 44.2, 23.9);
    #define P(q) vec3(noise(q), noise(q + a), noise(q + b))
    vec3 dx = P(p + vec3(e,0,0)) - P(p - vec3(e,0,0));
    vec3 dy = P(p + vec3(0,e,0)) - P(p - vec3(0,e,0));
    vec3 dz = P(p + vec3(0,0,e)) - P(p - vec3(0,0,e));
    #undef P
    return vec3(dy.z - dz.y, dz.x - dx.z, dx.y - dy.x) / (2. * e);
}
// x: distance to nearest cell, y: second nearest, z: cell id
vec3 voronoi(vec3 x) {
    vec3 i = floor(x), f = fract(x);
    float d1 = 8., d2 = 8., id = 0.;
    for (int k = -1; k <= 1; k++) for (int j = -1; j <= 1; j++) for (int h = -1; h <= 1; h++) {
        vec3 g = vec3(h, j, k), o = hash33(i + g), r = g + o - f;
        float d = dot(r, r);
        if (d < d1) { d2 = d1; d1 = d; id = hash13(i + g); } else if (d < d2) d2 = d;
    }
    return vec3(sqrt(d1), sqrt(d2), id);
}
// Interleaved gradient noise: cheap per-pixel dither for ray offsets / soft shadows
float dither(vec2 frag) { return fract(52.9829189 * fract(dot(frag + 5.588238 * mod(g_time.w, 64.), vec2(.06711056, .00583715)))); }
