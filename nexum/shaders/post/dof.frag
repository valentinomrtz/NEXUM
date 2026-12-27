#include "common/noise.glsl"
in vec2 v_uv; out vec4 o;
uniform sampler2D u_src, u_depth; uniform float u_focus, u_aperture, u_max_px;
float viewZ(vec2 uv) { float n = g_misc.z, f = g_misc.w, d = textureLod(u_depth, uv, 0.).r * 2. - 1.; return 2. * n * f / (f + n - d * (f - n)); }
float coc(float z) { return clamp((z - u_focus) / z * u_aperture, -1., 1.) * u_max_px; }
void main() {
    float cz = viewZ(v_uv), cc = coc(cz);
    vec3 acc = textureLod(u_src, v_uv, 0.).rgb; float w = 1.;
    float a0 = dither(gl_FragCoord.xy) * TAU;
    const int N = 36;
    for (int i = 0; i < N; i++) {
        float r = sqrt((float(i) + .5) / float(N)) * u_max_px, a = a0 + float(i) * 2.39996323;
        vec2 uv = v_uv + vec2(cos(a), sin(a)) * r * g_res.zw;
        float z = viewZ(uv), c = coc(z);
        float s = z > cz ? min(abs(c), abs(cc) * 1.5) : abs(c);   // background must not bleed over sharp foreground
        float k = smoothstep(r - 1.2, r + 1.2, s);
        vec3 col = min(textureLod(u_src, uv, 0.).rgb, vec3(24.));
        acc += col * k; w += k;
    }
    o = vec4(acc / w, 1.);
}
