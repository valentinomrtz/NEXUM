// Square chip that rounds into a spark as it ages. Premultiplied, partly additive.
in vec4 v_col; flat in float v_spin; in float v_age; out vec4 o;
void main() {
    vec2 p = rot(v_spin) * (gl_PointCoord * 2. - 1.);
    float d = mix(max(abs(p.x), abs(p.y)), length(p), smoothstep(0., .5, v_age));
    float a = (1. - smoothstep(.80, 1., d)) * v_col.a;
    o = vec4(v_col.rgb * a, a * mix(1., .35, v_age));
}
