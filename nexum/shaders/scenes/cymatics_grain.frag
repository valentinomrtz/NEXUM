flat in vec3 v_col; flat in float v_size; out vec4 o;
void main() {
    vec2 d = gl_PointCoord * 2. - 1.;
    float r = dot(d, d);
    if (v_size > 2.2 && r > 1.) discard;
    float k = v_size > 2.2 ? 1.25 - .6 * r - .3 * d.y : 1.;
    o = vec4(v_col * k, 1.);
}
