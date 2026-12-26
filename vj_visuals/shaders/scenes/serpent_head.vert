#include "scenes/serpent_common.glsl"
in vec3 in_pos, in_normal; in vec2 in_uv;                      // uv.x = part + ao, uv.y = cavity
out vec3 v_pos, v_n, v_t, v_rest, v_restn; out vec4 v_k; out vec2 v_x;
void main() {
    vec3 p = in_pos, n = in_normal;
    float part = floor(in_uv.x);
    if (mod(part, 2.) > .5) {                                   // lower jaw swings about its hinge
        vec3 c = vec3(0., -.03, .15);
        mat2 r = rot(-u_jaw);
        float tip = part > 4.5 ? .35 * sin(time * 9.) * smoothstep(.5, 1., p.z) * .15 : 0.;
        p.y += tip;
        p = p - c; p.yz = r * p.yz; p += c; n.yz = r * n.yz;
    }
    v_rest = in_pos; v_restn = in_normal;
    p = (u_head * vec4(p, 1.)).xyz;
    v_pos = p; v_n = normalize(mat3(u_head) * n); v_t = -normalize(u_head[2].xyz);
    v_x = vec2(0.); v_k = vec4(part, fract(in_uv.x) / .98, in_uv.y, raised(0.));
    EMIT(p);
}
