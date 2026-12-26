#include "common/noise.glsl"
uniform mat4 u_head, u_jaw;
uniform float u_out, u_home, u_age, u_crack, u_shatter, u_finish, u_lines, u_halo, u_wave, u_peak;
uniform vec2 u_slice;                          // amount, event id
const vec3 EYE = vec3(.275, .01, .47);         // inside each orbit, rest pose
mat3 axisAngle(vec3 k, float a) {
    float c = cos(a), s = sin(a), t = 1. - c;
    return mat3(t*k.x*k.x+c, t*k.x*k.y+s*k.z, t*k.x*k.z-s*k.y, t*k.x*k.y-s*k.z, t*k.y*k.y+c, t*k.y*k.z+s*k.x, t*k.x*k.z+s*k.y, t*k.y*k.z-s*k.x, t*k.z*k.z+c);
}
// Horizontal displacement of glitch band `id`.
float sliceShift(float id) {
    vec2 h = hash22(vec2(id, u_slice.y));
    return step(.45, h.x) * (h.y - .5) * u_slice.x * .85;
}
float sliceBand(float y) { return y * mix(4., 11., hash11(u_slice.y + 3.)) + 20.; }
// How far a shard with random number r is from home, 0..1.
float shardAway(float r) {
    float back = smoothstep(r * .55, r * .55 + .45, u_home);
    return u_out * (1. - back * back);
}
