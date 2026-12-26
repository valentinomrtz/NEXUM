#include "scenes/medusa_common.glsl"
uniform float u_phase;        // swim cycle, in cycles
uniform float u_pulse, u_len;
uniform vec4 u_place;         // resting position, scale
uniform vec4 u_char;          // seed, lean x, lean z, kick squeeze

float squeeze(float ph) { float x = fract(ph); return smoothstep(0., .17, x) * (1. - smoothstep(.17, .97, x)); }
float glide(float ph)   { float x = fract(ph); return smoothstep(0., .38, x) * (1. - smoothstep(.38, 1., x)); }

// Body motion as a pure function of (musical time, cycle), so anything trailing
// behind the animal is just this evaluated in the past.
void body(float tau, float ph, out vec3 pos, out mat3 basis) {
    float s = u_char.x;
    pos = u_place.xyz + u_place.w * vec3(.38 * sin(tau * .23 + s), .2 * sin(tau * .31 + s * 2.) + .30 * u_pulse * glide(ph), .3 * sin(tau * .19 + s * 3.));
    vec3 up = normalize(vec3(u_char.y + .20 * sin(tau * .27 + s * 1.3), 1., u_char.z + .16 * cos(tau * .21 + s)));
    vec3 x = normalize(cross(up, vec3(0., 0., 1.))), z = cross(x, up);
    float a = s + tau * .06;
    basis = mat3(x * cos(a) + z * sin(a), up, z * cos(a) - x * sin(a));
}
// th: angle, v: 0 apex .. 1 margin
vec3 bell(float th, float v, float ph, float shell) {
    float c = (squeeze(ph - .13 * v) + u_char.w * .30) * u_pulse;
    float a = v * 1.86;
    float r = pow(sin(a), .82) * (1. - .36 * c * v * v);
    float y = cos(a) * (.80 + .20 * c) + .10 * v * v * v * (1. - c);
    float lap = smoothstep(.72, 1., v);
    r *= 1. + lap * .035 * cos(th * 16.) + lap * .05 * sin(th * 3. + flow * .5) * (1. - c);
    y -= lap * (.045 * cos(th * 16.) - .05 * sin(th * 5. - flow * .7));
    vec3 p = vec3(sin(th) * r, y, cos(th) * r);
    return p * shell - vec3(0., .05 * (1. - shell) * 4., 0.);
}
vec3 sway(float s, float id) {
    float q = s * 1.7 - flow * .33;
    return vec3(noise(vec3(q, id * 3.7, 1.)), .25 * noise(vec3(q, id * 1.9, 5.)), noise(vec3(q, id * 2.3, 9.))) * pow(s, 1.25);
}
