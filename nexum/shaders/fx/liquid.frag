// The picture seen through moving liquid: refraction with dispersion, glints, and a ring on every kick.
#include "fx/common.glsl"
void main() {
    vec2 p = toP(v_uv), q = p * 2.1, g = vec2(0.);
    float A = 1., f = 1.;
    for (int i = 0; i < 5; i++) {
        float a = float(i) * 2.1 + .4;
        vec2 d = vec2(cos(a), sin(a));
        float w = cos(dot(q, d) * f * 2.2 + flow * (.55 + .16 * float(i)));
        g += d * w * A;
        q += d.yx * vec2(1, -1) * w * A * .28;
        A *= .62; f *= 1.55;
    }
    float r = length(p), x = r - beatPhase * 1.25;
    vec2 ring = p / max(r, 1e-3) * x * exp(-x * x * 160.) * 14. * kick;
    vec2 n = g + ring * 1.6;
    vec2 d = -n * .062 * u_amt / vec2(u_aspect, 1.);
    vec3 c = vec3(S(v_uv + d * .92).r, S(v_uv + d).g, S(v_uv + d * 1.10).b);
    vec3 N = normalize(vec3(-n * .55, 1.));
    float glint = pow(max(dot(N, normalize(vec3(-.45, .62, .64))), 0.), 26.);
    c += (luma(c) + .22) * glint * g_pal[4].rgb * 3. * u_amt;
    c *= 1. + .5 * u_amt * dot(N.xy, vec2(-.6, .8));          // slopes facing the light are brighter
    o = vec4(c, 1.);
}
