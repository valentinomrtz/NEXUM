#include "common/noise.glsl"
uniform sampler2D u_spine;                 // rows: position+radius, back direction+x, tangent (towards the tail)
uniform mat4 u_head;
uniform vec3 u_ages;                       // seconds since the last three kicks
uniform vec4 u_rows;
uniform float u_irid, u_ruffle, u_glow, u_jaw, u_drop_age, u_hot, u_len;
#ifdef SHADOW
uniform mat4 u_light;
#define EMIT(p) gl_Position = u_light * vec4(p, 1.)
#else
#define EMIT(p) gl_Position = g_viewproj * vec4(p, 1.)
#endif

struct Spine { vec3 p, u, b, t; float r; };
// x: 0 head .. 1 tail
Spine spineAt(float x) {
    float c = clamp(x, 0., 1.) * (511. / 512.) + .5 / 512.;
    vec4 a = textureLod(u_spine, vec2(c, 1. / 6.), 0.);
    Spine s;
    s.p = a.xyz; s.r = a.w;
    s.t = normalize(textureLod(u_spine, vec2(c, 5. / 6.), 0.).xyz);
    vec3 u = textureLod(u_spine, vec2(c, .5), 0.).xyz;
    s.u = normalize(u - s.t * dot(u, s.t));
    s.b = cross(s.t, s.u);
    return s;
}
// Cross section, th = 0 on the back, +-PI on the belly (slightly flattened).
float girth(float th) { return 1. - .13 * smoothstep(.55, 1., -cos(th)) + .05 * smoothstep(.75, 1., cos(th)); }
// Where the scales stand up (0..1): waves that run down from the head with the kicks, a shiver on the drop.
float raised(float x) {
    float s = x * u_len, w = 0.;
    for (int i = 0; i < 3; i++) w += exp(-pow((s - u_ages[i] * 13.) / 1.3, 2.)) * exp(-u_ages[i] * .7);
    w += smoothstep(0., .2, u_drop_age) * exp(-u_drop_age * .9) * (.45 + .35 * sin(s * 5. - u_drop_age * 22.));
    return min(w, 1.3) * u_ruffle * 1.5 + .12 * buildup * (.5 + .5 * sin(s * 9. - time * 14.));
}
// Light inside the body: the last four seconds of the track travel from head to tail.
float inner(float x) {
    float l = max(hist(.10, x * .9), .8 * hist(.5, x * .9));
    return l * l;
}
