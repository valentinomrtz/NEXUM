// Upsample the haze: a 4x4 box exactly cancels the 4x4 Bayer ray offsets, weighted to not bleed over edges.
in vec2 v_uv; out vec4 o;
uniform sampler2D u_low, u_depth;
void main() {
    vec2 n = vec2(textureSize(u_low, 0)), base = floor(v_uv * n - 1.5);
    vec4 q = g_inv_viewproj * vec4(vec3(v_uv, textureLod(u_depth, v_uv, 0.).r) * 2. - 1., 1.);
    float d = length(q.xyz / q.w - g_cam_pos.xyz), w = 1e-4;
    vec3 c = vec3(0.);
    for (int y = 0; y < 4; y++) for (int x = 0; x < 4; x++) {
        vec4 s = texelFetch(u_low, clamp(ivec2(base) + ivec2(x, y), ivec2(0), ivec2(n) - 1), 0);
        float k = 1. / (.02 + abs(s.a - d) / d);
        c += s.rgb * k; w += k;
    }
    o = vec4(c / w, 0.);
}
