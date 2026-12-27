#include "scenes/bloom_common.glsl"
in vec3 in_pos;
#ifdef SHADOW
uniform mat4 u_light;
#endif
out vec3 v_pos, v_n; out vec2 v_uv; out vec4 v_k;                // v_k: ring, random, ripple, life
void main() {
    float id = float(gl_InstanceID), u = in_pos.x, v = in_pos.y;
#ifdef LOOSE
    // Petals torn off: a few always drift by, the drop throws the rest.
    vec3 h = hash31(id * 1.31 + 2.), h2 = hash31(id * 2.17 + 7.);
    bool thrown = id > 18.;
    float life = 4.5 + 2.5 * h.x, t = thrown ? u_drop_age - h.y * .35 : mod(flow * .55 + h.x * 40., 14.), f = t / (thrown ? life : 14.);
    float s = (thrown ? smoothstep(0., .12, f) : smoothstep(0., .15, f)) * smoothstep(1., .75, f) * (.14 + .22 * h2.x * h2.x);
    vec3 dir = normalize(vec3(sin(id * GOLDEN), .35 + 1.1 * h2.y, cos(id * GOLDEN)));
    vec3 c = thrown ? dir * (.7 + (1. - exp(-t * 1.5)) * (2.1 + 2.4 * h2.z)) - vec3(0., .035 * t * t, 0.)
                    : vec3(sin(id * GOLDEN), 0., cos(id * GOLDEN)) * (1.4 + 2.3 * h2.z) + vec3(0., f * 4.4 - 1.8, 0.);
    c += vec3(noise(vec3(id, t * .5, 0.)), .5 * noise(vec3(id, t * .6, 5.)), noise(vec3(id, t * .5, 9.))) * .7;
    float w = pow(v + .012, .5) * pow(max(1. - pow(v, 3.), 0.), .6) * .52;
    vec3 q = vec3(u * w, .5 * u * u * w + .35 * (v - .5) * (v - .5), v - .5), n = normalize(vec3(-u * .9, 1., -.7 * (v - .5)));
    mat3 R = turn(normalize(h - .5), t * (.9 + 1.4 * h.z) + id) * turn(vec3(0., 1., 0.), id);
    v_pos = c + R * q * s * 1.6; v_n = R * n; v_k = vec4(.7, h.x, 0., 1.);
    if (f <= 0. || f >= 1.) v_pos = vec3(0., -90., 0.);
#else
    float k = pow((min(id, u_count.x) + .5) / u_count.x, .85), rp = ripple(k);
    v = 1. - pow(1. - v, 1.15);
    vec3 p = petal(id, u, v, rp);
    const float e = .012;
    vec3 du = petal(id, u + e, v, rp) - petal(id, u - e, v, rp), dv = petal(id, u, min(v + e, .995), rp) - petal(id, u, max(v - e, 0.), rp);
    v_pos = p; v_n = normalize(cross(dv, du));                   // inner face, towards the heart
    v_k = vec4(id >= u_count.x ? 1.2 : k, hash11(id * 1.7 + 3.), rp, 0.);
#endif
    v_uv = vec2(u, v);
#ifdef SHADOW
    gl_Position = u_light * vec4(v_pos, 1.);
#else
    gl_Position = g_viewproj * vec4(v_pos, 1.);
#endif
}
