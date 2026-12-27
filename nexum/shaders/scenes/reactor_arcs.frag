in vec2 v_uv; in float v_a; out vec4 o;
void main() {
    float d = abs(v_uv.y);
    float core = exp(-d * d * 60.), glow = exp(-d * d * 6.) * (1. - d);
    o = vec4((g_pal[4].rgb * core * 3. + mix(g_pal[2].rgb, g_pal[3].rgb, v_uv.x) * glow * 1.4) * v_a * smoothstep(1., .6, v_uv.x), 0.);
}
