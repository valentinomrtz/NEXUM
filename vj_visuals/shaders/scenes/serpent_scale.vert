// One scale (or belly plate) per instance, bent onto the body. in_pos.x: across -1..1, in_pos.y: root 0 .. tip 1.
#include "scenes/serpent_common.glsl"
in vec3 in_pos;
out vec3 v_pos, v_n, v_t; out vec4 v_k; out vec2 v_x;
void main() {
    float a = in_pos.x, b = in_pos.y;
    const float HALF = 2.42;                                   // scales cover |th| < HALF, plates the rest
    float id = float(gl_InstanceID), rnd = hash11(id * .73 + 5.);
#ifdef PLATE
    float x0 = (id + .5) / u_rows.z, len = 1.7 / u_rows.z;
    float w = 1. - .30 * b * b * a * a;
    float th = PI + a * (PI - HALF + .16) * w, lift = .05 * b + .015 * (1. - a * a), dl = .05, dk = 0.;
    float up = raised(x0) * .25;
#else
    float row = floor(id / u_rows.y), col = id - row * u_rows.y;
    float x0 = pow((row + .5) / u_rows.x, 1.12), len = 2.9 / u_rows.x;
    float th0 = ((col + .5 + .5 * mod(row, 2.)) / u_rows.y * 2. - 1.) * HALF;
    float w = (.35 + .9 * b) * pow(max(1. - pow(b, 2.6), 0.), .62) * 1.22;             // shield outline
    float back = smoothstep(.9, 0., abs(th0));                                         // larger, sharper keels on the back
    float th = th0 + a * w * HALF / u_rows.y * 1.12;
    float keel = (.07 + .08 * back) * (1. - abs(a)) * smoothstep(0., .35, b);
    float up = raised(x0) * (.6 + .7 * rnd);
    float lift = .012 + (.10 + .06 * back) * b + keel + up * b * (.20 + .16 * back), dl = .10 + up * .3, dk = -.10 * sign(a) * (1. + back);
#endif
    Spine s = spineAt(x0 + b * len);
    vec3 d = s.u * cos(th) + s.b * sin(th), e = s.b * cos(th) - s.u * sin(th);
    float fat = s.r / .5;
    vec3 p = s.p + d * (s.r * girth(th) + lift * fat);
    v_n = normalize(d - s.t * dl * fat / max(len * u_len, 1e-4) * .55 - e * dk * 3.6);
    v_pos = p; v_t = s.t; v_x = vec2(x0, th); v_k = vec4(b, rnd, abs(a), up);
    EMIT(p);
}
