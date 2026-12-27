flat in vec3 v_col; out vec4 o;
void main() {
    float r = length(gl_PointCoord * 2. - 1.);
    o = vec4(v_col * smoothstep(1., .75, r) * (.6 + .5 * r * r), 0.);
}
