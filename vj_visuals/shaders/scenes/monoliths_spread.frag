#include "scenes/monoliths_common.glsl"
out vec4 o;
// Light bleeding from lit blocks to their neighbours, and the average height for ambient occlusion
void main() {
    ivec2 c = ivec2(gl_FragCoord.xy); vec4 s = vec4(0.); float wa = 0., wg = 0.;
    for (int y = -4; y <= 4; y++) for (int x = -4; x <= 4; x++) {
        ivec2 q = clamp(c + ivec2(x, y), 0, N - 1); float d2 = float(x * x + y * y);
        float g = exp(-d2 * .13), a = exp(-d2 * .35); vec4 l = texelFetch(u_look, q, 0);
        s.rgb += glowColor(l.w) * l.z * g; wg += g;
        s.a += texelFetch(u_state, q, 0).x * a; wa += a;
    }
    o = vec4(s.rgb / wg, s.a / wa);
}
