// Dorsal blades: a flattened, backswept thorn per instance.
#include "scenes/serpent_common.glsl"
in vec3 in_pos;
out vec3 v_pos, v_n, v_t; out vec4 v_k; out vec2 v_x;
void main() {
    float id = float(gl_InstanceID), x = pow((id + .8) / u_rows.w, 1.05), a = in_pos.x * PI, h = in_pos.y;
    Spine s = spineAt(x);
    float size = s.r * (1.15 + .35 * mod(id, 2.)) * (1. + .5 * smoothstep(.12, .0, x)) * (1. + .22 * raised(x));
    float sweep = 1.15 - .5 * min(raised(x), 1.);
    float w = pow(1. - h, .85);
    vec3 off = s.t * cos(a) * .30 * w + s.b * sin(a) * .085 * w;
    vec3 p = s.p + s.u * s.r * .93 + (s.u * h + s.t * sweep * h * h + off) * size;
    v_n = normalize(s.t * cos(a) * .3 + s.b * sin(a) + s.u * .15);
    v_pos = p; v_t = s.t; v_x = vec2(x, 0.); v_k = vec4(h, hash11(id), 0., raised(x));
    EMIT(p);
}
