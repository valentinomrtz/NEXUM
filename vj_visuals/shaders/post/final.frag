// HDR -> display. Bloom, lens, grade, tone map, projector calibration, grain.
#include "common/noise.glsl"
in vec2 v_uv; out vec4 o;
uniform sampler2D u_src, u_bloom;
uniform float u_bloom_amt, u_exposure, u_aberration, u_vignette, u_grain, u_contrast, u_saturation, u_master, u_strobe;
uniform vec4 u_proj;      // projector: amount, gamma, saturation, black crush
uniform vec3 u_wall;      // inverse wall tint, white = neutral
vec3 fetch(vec2 uv) { return textureLod(u_src, uv, 0.).rgb + textureLod(u_bloom, uv, 0.).rgb * u_bloom_amt; }
// AgX-like filmic curve: keeps saturated neon from skewing to flat primaries.
vec3 tonemap(vec3 c) {
    const mat3 A = mat3(.842479, .0423283, .0423757, .0784336, .878469, .0784336, .0792238, .0791661, .879143);
    const mat3 I = mat3(1.19688, -.0528969, -.0529716, -.0980209, 1.15190, -.0980434, -.0990297, -.0989612, 1.15107);
    c = A * max(c, 1e-6);
    c = clamp((log2(c) + 12.47393) / 16.5, 0., 1.);
    vec3 x2 = c * c, x4 = x2 * x2;
    c = 15.5 * x4 * x2 - 40.14 * x4 * c + 31.96 * x4 - 6.868 * x2 * c + .4298 * x2 + .1191 * c - .00232;
    float l = luma(c);
    c = pow(max(c, 0.), vec3(1.18));             // punchy look
    c = l + 1.32 * (c - l) + (luma(c) - l) * .0;
    c = I * c;
    return clamp(c, 0., 1.);                     // already display-encoded
}
void main() {
    vec2 d = v_uv - .5; float r2 = dot(d, d);
    vec2 ab = d * r2 * u_aberration;
    vec3 c = vec3(fetch(v_uv + ab).r, fetch(v_uv).g, fetch(v_uv - ab).b);
    c *= u_exposure * mix(1., smoothstep(1.05, .15, r2 * 1.9), u_vignette);
    c = tonemap(c);
    float l = luma(c);
    c = l + (c - l) * u_saturation;
    c = clamp((c - .45) * u_contrast + .45, 0., 1.);
    // Projector on a wall: no true black and washed colour, so lift mids, push chroma, crush the haze floor.
    if (u_proj.x > 0.) {
        vec3 p = max(c - u_proj.w, 0.) / (1. - u_proj.w);
        p = pow(p, vec3(1. / u_proj.y));
        float pl = luma(p); p = pl + (p - pl) * u_proj.z;
        c = mix(c, clamp(p * u_wall, 0., 1.), u_proj.x);
    }
    c += (hash12(gl_FragCoord.xy + fract(time) * 917.) - .5) * u_grain * (1. - .6 * l);
    c = mix(c, vec3(1.), u_strobe);
    c += (hash12(gl_FragCoord.xy * 1.7 + 3.) - .5) / 255.;   // dither, no banding on gradients
    o = vec4(clamp(c, 0., 1.) * u_master, 1.);
}
