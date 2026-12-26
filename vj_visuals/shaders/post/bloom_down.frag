in vec2 v_uv; out vec4 o;
uniform sampler2D u_src; uniform vec2 u_px; uniform float u_first; uniform float u_threshold;
vec3 S(vec2 d) { return textureLod(u_src, v_uv + d * u_px, 0.).rgb; }
vec3 K(vec3 c) { return c / (1. + luma(c) * .25); }   // Karis-style weight: tames fireflies on the first mip
void main() {
    vec3 a = S(vec2(-2, 2)), b = S(vec2(0, 2)), c = S(vec2(2, 2)), d = S(vec2(-2, 0)), e = S(vec2(0)), f = S(vec2(2, 0)),
         g = S(vec2(-2, -2)), h = S(vec2(0, -2)), i = S(vec2(2, -2)), j = S(vec2(-1, 1)), k = S(vec2(1, 1)), l = S(vec2(-1, -1)), m = S(vec2(1, -1));
    vec3 r;
    if (u_first > .5) {
        r = K((j + k + l + m) * .25) * .5 + (K((a + b + d + e) * .25) + K((b + c + e + f) * .25) + K((d + e + g + h) * .25) + K((e + f + h + i) * .25)) * .125;
        float y = luma(r);
        r *= smoothstep(0., 1., (y - u_threshold * .5) / max(u_threshold, 1e-3));
        r = min(r, vec3(40.));
    } else r = e * .125 + (a + c + g + i) * .03125 + (b + d + f + h) * .0625 + (j + k + l + m) * .125;
    o = vec4(max(r, 0.), 1.);
}
