// Stamens: a curved thread with a swollen luminous anther. in_pos.x: around, in_pos.y: base .. tip.
#include "scenes/bloom_common.glsl"
in vec3 in_pos; out vec3 v_n, v_pos; out vec3 v_k;
vec3 thread(float v, float th, float lean, float len, float h) {
    float a = lean * .55, b = lean * (1.1 + h) + .001;
    vec2 c = len * vec2(cos(a) - cos(a + b * v), sin(a + b * v) - sin(a)) / b;
    return vec3(sin(th), 0., cos(th)) * (.05 + .20 * lean + c.x) + vec3(0., .22 + c.y, 0.);
}
void main() {
    float id = float(gl_InstanceID), k = sqrt((id + .5) / u_count.z), th = id * GOLDEN, h = hash11(id + .4);
    float v = in_pos.y, rp = ripple(k * .25);
    float lean = k * mix(.35, 1.15, clamp(u_open, 0., 1.35)) * (1. + .5 * rp) + .05 * noise(vec3(th * 3., flow * .5, 0.));
    float len = mix(.62, .80, h) * mix(.85, 1.05, k) * (1. + .15 * bass);
    vec3 p = thread(v, th, lean, len, h), t = normalize(thread(v + .02, th, lean, len, h) - p);
    float bulb = smoothstep(.84, .90, v) * sqrt(max(1. - pow((v - .94) / .062, 2.), 0.));
    float r = mix(.0065, .0035, v) * step(v, .999) + .021 * bulb * (.7 + .6 * h);
    vec3 x = normalize(cross(t, vec3(.01, 1., .02))), y = cross(t, x);
    float a = in_pos.x * PI;
    v_n = x * cos(a) + y * sin(a);
    v_pos = p + v_n * r; v_k = vec3(v, h, spec(.05 + .9 * fract(id / u_count.z * 3.)));
    gl_Position = g_viewproj * vec4(v_pos, 1.);
}
