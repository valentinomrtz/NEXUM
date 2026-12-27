// Departure board: a wall of tiles flips in perspective, in a wave, with a glint as each one passes the light.
#include "transitions/common.glsl"
void main() {
    vec2 n = vec2(floor(5. * u_aspect + .5), 5.), g = floor(v_uv * n), ctr = (g + .5) / n, sz = vec2(u_aspect, 1.) / n;
    float wave_ = (ctr.x * .62 + ctr.y * .28 + .10 * hash12(g + u_seed));
    float th = ease((u_t * 1.75 - wave_ * .75)) * PI;
    // The tile is a plane turned by th around its vertical axis; the eye is D tile-heights away.
    vec2 q = toP(v_uv) - toP(ctr);
    float D = 3.6 * sz.y, c = cos(th), s = sin(th);
    // eye (0,0,D), pixel (q.x, q.y, 0), plane normal (s,0,c)
    float den = q.x * s - D * c, k = -D * c / (abs(den) < 1e-5 ? 1e-5 : den);
    vec3 hit = vec3(q * k, D * (1. - k));
    vec2 l = vec2(dot(hit.xz, vec2(c, -s)), hit.y) / (1. - .17 * s);                       // on the tile, shrunk a bit to stay inside its cell
    vec2 e = abs(l) / (sz * .5);
    bool on = k > 0. && max(e.x, e.y) <= 1. ;
    float flat_ = smoothstep(.0, .02, s);
    vec3 col = (B(.5 + (v_uv - .5) * .8) * .20 + palCycle(ctr.x * .5 + .2) * .04) * flat_;   // B waits in the dark behind the wall
    if (on || flat_ == 0.) {
        if (flat_ == 0.) l = q * (c < 0. ? vec2(-1., 1.) : vec2(1.));
        vec2 uv = ctr + l / vec2(u_aspect, 1.) * (c < 0. ? vec2(-1., 1.) : vec2(1.));
        col = c >= 0. ? A(uv) : B(uv);
        float lit = mix(1., .30 + .70 * abs(c), flat_), gl = pow(sat(1. - abs(abs(c) - .72) * 5.), 3.) * flat_;
        col = col * lit + (g_pal[3].rgb * .10 + col) * gl * 1.4;
        col += palCycle(.4) * smoothstep(.93, 1., max(e.x, e.y)) * s * 1.4;
    }
    o = vec4(col, 1.);
}
