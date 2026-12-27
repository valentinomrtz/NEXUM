in vec2 v_uv; out vec4 o;
uniform sampler2D u_src, u_add; uniform vec2 u_px; uniform float u_mix;
void main() {
    vec3 s = vec3(0.);
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++)
        s += textureLod(u_src, v_uv + vec2(x, y) * u_px, 0.).rgb * float((2 - abs(x)) * (2 - abs(y)));
    o = vec4(mix(textureLod(u_add, v_uv, 0.).rgb, s / 16., u_mix), 1.);
}
