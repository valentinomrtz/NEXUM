in vec3 v_c; flat in float v_star; out vec4 o;
void main() {
    vec2 p = gl_PointCoord * 2. - 1.; float r = length(p), k;
    if (v_star > .5) {
        vec2 a = abs(p), d = abs(vec2(p.x + p.y, p.x - p.y)) * .7071;
        k = .010 / (a.x + .012) * exp(-a.y * 4.5) + .010 / (a.y + .012) * exp(-a.x * 4.5) + .35 * .008 / (min(d.x, d.y) + .012) * exp(-r * 9.) + exp(-r * r * 90.) * 1.5;
        k *= smoothstep(1., .5, r) * smoothstep(.0, .05, k);
    } else k = exp(-r * r * 6.) * 1.5;
    o = vec4(v_c * k, 1.);
}
