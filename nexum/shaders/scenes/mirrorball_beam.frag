#include "scenes/mirrorball_common.glsl"
in vec3 v_pos; in vec3 v_prof; flat in vec3 v_col, v_dir; out vec4 o;
void main() {
    if (v_pos.y < 0.) discard;
    vec3 E = eye() - v_pos; float d = length(E), x = v_prof.x / v_prof.y;
    float s1 = texture(u_smoke, v_pos * .06 + vec3(.01, -.012, .01) * flow).r, s2 = texture(u_smoke, v_pos * .2 + vec3(-.02, -.02, .02) * flow).r;
    float h = .15 + 3. * pow(s1 * .6 + s2 * .45, 2.8);
    float r = exp(-x * x * 3.) * (1. - smoothstep(.75, 1., abs(x)));
    float fwd = pow(1.25 - dot(v_dir, E / d) * .8, -1.4);
    o = vec4(v_col * r * h * (.10 / (v_prof.y + .06)) * .55 * fwd * smoothstep(.5, 3.5, d) * smoothstep(1., .8, v_prof.z), 0.);
}
