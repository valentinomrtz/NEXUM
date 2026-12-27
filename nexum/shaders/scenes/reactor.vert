#include "scenes/reactor_common.glsl"
in vec3 in_pos, in_normal; in vec2 in_uv;
uniform mat4 u_model, u_vp;
uniform int u_part;          // 0 carrier, 1 race, 2 shell
uniform vec4 u_ring;         // radius, half thickness, half width, index
out vec3 v_pos, v_n, v_lp, v_ln; out vec2 v_id;
void main() {
    vec3 p = in_pos, n = in_normal;
    float e = u_open;
    if (u_part == 2) {
        // Petals: slide out along their own direction and hinge open
        vec3 c = plateCentre(normalize(p));
        float pole = step(.999, abs(c.y)), s = hash13(c * 7.) - .5;
        float a = e * (.55 + .5 * s) * (1. - pole) * sign(c.y);
        vec3 ax = normalize(cross(vec3(0, 1, 0), c + vec3(1e-4, 0, 0)));
        vec3 q = p - c; 
        q = q * cos(a) + cross(ax, q) * sin(a) + ax * dot(ax, q) * (1. - cos(a));
        n = n * cos(a) + cross(ax, n) * sin(a) + ax * dot(ax, n) * (1. - cos(a));
        p = c + q + c * (e * (.42 + .35 * s) + .035 * u_kick + pole * e * .12);
    } else {
        int cls = int(floor(in_uv.y));
        float ang = fract(in_uv.y) / .999 * TAU;
        vec3 r = vec3(cos(ang), sin(ang), 0.);
        float s = hash11(floor(ang * 40.) + u_ring.w * 13.);
        float ax = cls == 3 ? 1. : (cls == 4 ? -1. : 0.);
        p += abs(ax) * r * e * (.05 + .22 * s) + vec3(0, 0, ax) * (e * (.16 + .3 * s) + .02 * u_kick);
    }
    v_lp = in_pos; v_ln = in_normal; v_id = in_uv;
    v_pos = (u_model * vec4(p, 1.)).xyz;
    v_n = mat3(u_model) * n;
#ifdef OWN_VP
    gl_Position = u_vp * vec4(v_pos, 1.);
#else
    gl_Position = g_viewproj * vec4(v_pos, 1.);
#endif
}
