in vec4 v_c; in float v_soft; out vec4 o;
void main() {
    float r = length(gl_PointCoord * 2. - 1.);
    float m = mix(exp(-r * r * 4.), 1., v_soft) * smoothstep(1., .75, r);
    o = vec4(v_c.rgb * m, 0.);
}
