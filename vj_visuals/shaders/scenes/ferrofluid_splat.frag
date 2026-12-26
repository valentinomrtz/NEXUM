#include "scenes/ferrofluid_atlas.glsl"
flat in vec4 v_s; flat in vec2 v_w; in vec3 v_d; out vec4 o;
void main() {
    vec3 d = normalize(v_d);
    float c = dot(d, v_s.xyz); vec3 t = d * c - v_s.xyz; float sn = length(t);
    float x = atan(sn, c) / v_w.x;
    if (x >= 1.) discard;
    // Rosensweig profile: rounded needle tip, concave flank, foot that melts into the bath
    float e = v_w.y, q = sqrt(x * x + e * e), m = sqrt(1. + e * e) - e, y = 1. - (q - e) / m;
    float h = v_s.w * pow(y, 2.3);
    float dh = v_s.w * 2.3 * pow(y, 1.3) * (-x / (q * m)) / v_w.x;
    float w = exp(FIELD_K * h);
    o = vec4(w - 1., w * dh * t / max(sn, 1e-5));
}
