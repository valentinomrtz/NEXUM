// One grain per texel. 0: position + heat, 1: velocity + unused
#include "scenes/cymatics_common.glsl"
in vec2 v_uv;
layout(location = 0) out vec4 o_pos;
layout(location = 1) out vec4 o_vel;
uniform sampler2D u_pos, u_vel;
uniform float u_impulse, u_blast, u_agitation;
uniform bool u_reset;
const float G = 3.4;
vec3 gauss3(vec2 s) {
    vec3 a = hash33(vec3(s, 1.3)), b = hash33(vec3(s.yx, 7.1));
    return sqrt(-2. * log(max(a, 1e-4))) * cos(TAU * b);
}
void main() {
    ivec2 id = ivec2(gl_FragCoord.xy);
    vec4 seed = vec4(hash33(vec3(id, 3.)), hash12(vec2(id) + 91.7));
    if (u_reset) {
        float r = sqrt(seed.x) * .985, a = seed.y * TAU;
        o_pos = vec4(r * cos(a), .0, r * sin(a), 0.); o_vel = vec4(0); return;
    }
    vec4 P = texelFetch(u_pos, id, 0), V = texelFetch(u_vel, id, 0);
    vec3 p = P.xyz, v = V.xyz;
    float dt = min(dtime, .05);
    vec3 rnd = gauss3(vec2(id) + fract(time * 7.13) * 311.);
    vec3 f = plate(p.xz);
    vec2 n = f.yz / max(length(f.yz), 1e-3);

    // Where this grain wants to rest inside the ridge; a few stragglers stay further out like real dust.
    float off = (seed.z + seed.w - 1.) * RIDGE * (seed.x > .93 ? 3.5 : 1.);
    float e = nodeDist(f) - off, ridge = max(0., 1. - abs(nodeDist(f)) / RIDGE);
    float rest = plateY(f) + ridge * RIDGE * .75 * sqrt(seed.y);
    bool grounded = p.y <= rest + .004 && v.y <= 0.;

    if (grounded) {
        float far = smoothstep(.2, 2., abs(e) / RIDGE);
        vec2 want = -n * clamp(e * 7., -.8, .8) * (.5 + u_agitation);
        v.xz = mix(want, v.xz, exp(-14. * dt));
        // Vibration rattles the grain where the plate moves, and spreads sand along the lines.
        p.xz += rnd.xz * sqrt(dt) * (.003 + .045 * far * u_agitation);
        p.xz += vec2(-n.y, n.x) * rnd.y * sqrt(dt) * .02;
        p.y = mix(rest, p.y, exp(-25. * dt)); v.y = 0.;
        // Restless skipping while a build-up shakes the plate.
        if (hash13(vec3(id, fract(time) * 977.)) < buildup * dt * 9.) v.y = .15 + .55 * seed.w * buildup;
        if (u_impulse > 0. && seed.w < .3) {
            float s = hash12(vec2(id) + fract(time * 3.7) * 53.);
            v.y = u_impulse * (.1 + .9 * s * s * s);
            v.xz += rnd.xz * .025 * v.y;
        }
    } else {
        v.y -= G * dt;
        v.xz *= exp(-.9 * dt);
    }
    if (u_blast > 0.) {
        float s = hash12(vec2(id) * 1.7 + 5.);
        float r = length(p.xz);
        v = vec3(p.x, 0., p.z) * (.25 + .5 * s) + vec3(-p.z, 0., p.x) * .7 + rnd * .16;
        float jet = smoothstep(-.15, .55, noise(vec3(p.xz * 3.2, seed.x * .15 + time)));    // plumes, not a uniform sheet
        v.y = (.35 + 2.9 * s * sqrt(s)) * (1.15 - .55 * r) * (.35 + 1.1 * jet);
    }
    v = clamp(v, -6., 6.);
    p += v * dt;
    float floorY = plateY(plate(p.xz));
    if (p.y < floorY) { p.y = floorY; v.y = v.y < -.5 ? -v.y * .28 : 0.; }
    float r = length(p.xz);
    if (r > .985) { p.xz *= .985 / r; v.xz -= 1.4 * p.xz * max(dot(v.xz, p.xz), 0.); }
    float heat = max(sat(length(v) * .9), P.w * exp(-2.2 * dt));
    if (any(isnan(p)) || any(isnan(v)) || p.y > 9.) { p = vec3(seed.x - .5, .5, seed.y - .5); v = vec3(0); }
    o_pos = vec4(p, heat); o_vel = vec4(v, 0.);
}
