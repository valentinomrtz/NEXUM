#include "scenes/ferrofluid_atlas.glsl"
uniform sampler2D u_field;
uniform vec4 u_poles[5];      // direction, strength
uniform float u_wobble;
vec2 atlasUV(vec3 d) {
    vec3 a = abs(d); int k = a.x >= a.y && a.x >= a.z ? 0 : (a.y >= a.z ? 1 : 2);
    float m = d[k];
    vec2 q = vec2(d[(k + 1) % 3], d[(k + 2) % 3]) / abs(m) / GUTTER;
    return (vec2(k, m > 0. ? 0. : 1.) + .5 + .5 * q) / vec2(3., 2.);
}
float spikeHeight(vec3 d) { return log(1. + max(textureLod(u_field, atlasUV(d), 0.).x, 0.)) / FIELD_K; }
// xyz: tangential gradient of the radius, w: radius. `spiky` scales the needles (satellites have fewer).
vec4 surf(vec3 d, float spiky) {
    vec4 f = textureLod(u_field, atlasUV(d), 0.);
    float S = 1. + max(f.x, 0.);
    vec4 r = vec4(f.yzw / S, log(S) / FIELD_K) * spiky;
    r.w += 1.;
    const vec3 K[4] = vec3[4](vec3(1.9, 1.1, .4), vec3(-.8, 2.3, 1.3), vec3(1.2, -1.6, 2.2), vec3(-2.7, .3, -1.5));
    for (int i = 0; i < 4; i++) {
        float ph = dot(d, K[i]) + flow * (.7 + .23 * float(i)) + float(i) * 1.7;
        r += vec4(K[i] * cos(ph), sin(ph)) * u_wobble;
    }
    for (int i = 0; i < 5; i++) {
        float g = .11 * u_poles[i].w * spiky * exp(4. * (dot(d, u_poles[i].xyz) - 1.));
        r += vec4(u_poles[i].xyz * 4., 1.) * g;
    }
    r.xyz -= d * dot(d, r.xyz);
    return r;
}
