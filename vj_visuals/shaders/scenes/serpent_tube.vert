#include "scenes/serpent_common.glsl"
in vec3 in_pos;
out vec3 v_pos, v_n, v_t; out vec4 v_k; out vec2 v_x;
void main() {
    float th = in_pos.x * PI, x = in_pos.y;
    Spine s = spineAt(x);
    vec3 d = s.u * cos(th) + s.b * sin(th), p = s.p + d * s.r * girth(th) * .985;
    v_pos = p; v_n = d; v_t = s.t; v_x = vec2(x, th); v_k = vec4(0., .5, .5, raised(x));
    EMIT(p);
}
