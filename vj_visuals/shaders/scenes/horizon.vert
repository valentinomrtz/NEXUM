#include "common/noise.glsl"
in vec3 in_pos;
uniform float u_height;
out vec3 v_pos, v_n; out float v_age, v_amp, v_x;
float H(vec2 xz, out float amp) {
    float age = sat((8. - xz.y) / 34.);
    float x = abs(xz.x) / 15.;
    float valley = smoothstep(.05, .55, x);
    amp = hist(pow(sat(x), 1.1) * .92 + .02, age);
    float ridge = 1. - abs(noise(vec3(xz.x * .33, (xz.y - flow * 2.2) * .33, 3.))) * 1.8;
    float rough = ridge * .8 + .35 * noise(vec3(xz.x * 1.1, (xz.y - flow * 2.2) * 1.1, 9.));
    return valley * (rough * 2.2 + amp * 2.6 * (1. - age * .5)) * u_height * 1.5 + (1. - valley) * wave(xz.x * .1 + .5) * .12 * (1. - age);
}
void main() {
    float d = in_pos.z + .5;                 // 0..1, dense near the camera
    vec2 xz = vec2(in_pos.x * 34. * (1. + 0.6 * (1. - d)), 8. - 34. * pow(1. - d, 1.35));
    float a;
    v_pos = vec3(xz.x, H(xz, a), xz.y);
    float e = .09, t0;
    v_n = normalize(vec3(H(xz - vec2(e, 0.), t0) - H(xz + vec2(e, 0.), t0), 2. * e, H(xz - vec2(0., e), t0) - H(xz + vec2(0., e), t0)));
    v_amp = a; v_age = sat((8. - xz.y) / 34.); v_x = xz.x;
    gl_Position = g_viewproj * vec4(v_pos, 1.);
}
