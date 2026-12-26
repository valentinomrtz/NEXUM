// Diagonal blades slide apart one after the other; each blade carries its piece of picture and a lit edge.
#include "transitions/common.glsl"
void main() {
    const float N = 9.;
    vec2 ax = normalize(vec2(1., .38)), p = toP(v_uv);
    vec2 q = vec2(dot(p, ax), dot(p, vec2(-ax.y, ax.x)));
    float half_ = .5 * (u_aspect * ax.y + ax.x), y = (q.y / half_ * .5 + .5) * N, id = floor(y), f = fract(y);
    float dir = mod(id, 2.) * 2. - 1., delay = abs(id - (N - 1.) * .5) / N * .55 + .08 * hash11(id + u_seed);
    float t = ease((u_t * 1.34 - delay) / 1.), len = u_aspect * 1.18;
    float x = q.x * dir / len + .5;                                       // 0..1 along the blade's travel
    float e = t * 1.12 - .06 - x;                                         // > 0 : B's blade is here
    vec2 slide = ax * dir * len;
    vec3 c = e > 0. ? B(toUV(p - slide * (t - 1.) * .55)) : A(toUV(p - slide * t * .55));
    float k = bell(t), seam = min(f, 1. - f);
    c *= mix(1., .35 + .65 * smoothstep(0., .10, seam), sqrt(k));         // depth between blades
    if (e <= 0.) c *= mix(1., smoothstep(0., .16, -e), k * .6);
    o = vec4(c + mix(g_pal[2].rgb, g_pal[4].rgb, .5) * exp(-abs(e) * 160.) * 5. * k + palCycle(id * .13) * exp(-abs(e) * 20.) * .5 * k, 1.);
}
