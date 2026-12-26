#include "scenes/monoliths_common.glsl"
layout(location = 0) out vec4 o_state; layout(location = 1) out vec4 o_look;
uniform int u_a, u_b;
uniform float u_mix, u_height, u_impact, u_glow, u_tilt, u_drop_wave, u_step;
uniform vec2 u_kick_wave; uniform vec3 u_orb;

// Typographic glyphs on a 15 x 15 block tile, q in -1..1
float glyph(vec2 q, float k) {
    vec2 a = abs(q); float r = length(q);
    if (k < 1.) return step(abs(r - .62), .24);                                  // O
    if (k < 2.) return step(min(a.x, a.y), .22);                                 // +
    if (k < 3.) return step(abs(a.x - a.y), .30);                                // X
    if (k < 4.) return step(.0, sin(q.y * 11.));                                 // stripes
    if (k < 5.) return step(abs(length(q + 1.) - 1.35), .30) + step(length(q + 1.), .55);   // quarter arcs
    if (k < 6.) return step(abs(q.y + a.x * .9 - .35), .32);                     // chevron
    if (k < 7.) return step(max(a.x, a.y), .95) - step(max(a.x, a.y), .5) + step(max(a.x, a.y), .2);  // target
    return step(.0, sin(q.x * 11.) * sin(q.y * 11.));                            // checker
}
// One arrangement: x = height 0..1.6, y = yaw, z = glow, w = hue
vec4 arrange(int id, vec2 cell, vec2 p) {
    float r = length(p), rnd = hash12(cell + 3.);
    float spark = step(.955, rnd) * (.25 + 1.5 * spec(fract(rnd * 77.)));
    if (id == 0) {           // crossing swells
        float a = sin(p.x * .75 + flow * .9) + sin(dot(p, vec2(.35, .8)) - flow * .7) + .7 * sin(length(p - vec2(4., -3.)) * 1.1 - flow * 1.3);
        float h = a / 2.7 * .5 + .5;
        return vec4(h * h * 1.45, 0., spark + smoothstep(.82, .97, h) * (.5 + bass), .15 + .7 * h);
    }
    if (id == 1) {           // rings: each kick travels outwards through the bass history
        float b = hist(.09, r * .062) , w = .5 + .5 * cos(r * 2.1 - flow * 1.6);
        return vec4(b * 1.0 * exp(-r * .05) + w * w * .55, atan(p.y, p.x) * step(.6, r), smoothstep(.55, .95, b) * exp(-r * .10) * 1.1 + spark * .6, fract(r * .055) * .9);
    }
    if (id == 2) {           // glyphs, reset tile by tile
        vec2 c = cell + 7., t = floor(c / 15.), q = (mod(c, 15.) - 7.) / 7.;
        float beat = g_beat.z + beatPhase, turn = floor((beat + hash12(t) * 8.) / 8.);
        if (max(abs(q.x), abs(q.y)) > .98) return vec4(0., 0., 0., .5);
        float k = floor(hash12(t + turn * 1.7) * 8.), quarter = floor(hash12(t * 3. + turn) * 4.);
        for (float i = 0.; i < quarter; i++) q = vec2(-q.y, q.x);
        float g = sat(glyph(q, k)), lit = step(.52, hash12(t + turn * 5.1));
        return vec4(g * (.75 + .35 * spec(hash12(t))), 0., g * lit * (.55 + .9 * kick) + (1. - g) * spark * .5, hash12(t * 7. + turn));
    }
    if (id == 3) {           // spheres rolling under the floor
        float h = 0., hue = 0., wsum = 1e-3;
        for (int i = 0; i < 5; i++) {
            float f = float(i), R = 1.5 + .55 * sin(f * 2.4) + .35 * bass;
            vec2 c = vec2(sin(flow * (.31 + .05 * f) + f * 1.9), cos(flow * (.27 + .04 * f) + f * 2.6)) * (1.6 + f * .95);
            float s = sqrt(max(R * R - dot(p - c, p - c), 0.)); h = max(h, s); hue += s * f * .23; wsum += s;
        }
        return vec4(h * .95, 0., spark * .8 + smoothstep(1.45, 1.75, h) * .9, sat(hue / wsum));
    }
    if (id == 4) {           // spectrum city, mirrored, scrolling back in time
        float x = abs(p.x) / 9., age = sat((8. - p.y) / 18.);
        float h = hist(pow(x, 1.15) * .95 + .02, age * .7);
        h = floor(h * 9. + .5 * rnd) / 9.;
        return vec4(h * 1.75 * (1. - age * .35), 0., smoothstep(.55, .9, h) * 1.1 + spark * .5, sat(x + .1));
    }
    // vortex
    float a = atan(p.y, p.x), arm = .5 + .5 * sin(a * 3. - r * .95 + flow * 1.1);
    return vec4(arm * arm * 1.35 * smoothstep(0., 2., r), a + r * .35 - flow * .4, smoothstep(.93, 1., arm) * (.6 + kick) + spark * .7, fract(a / TAU + .5) );
}
void main() {
    ivec2 c = ivec2(gl_FragCoord.xy); vec2 cell = vec2(c), p = cellPos(cell);
    vec4 st = texelFetch(u_state, c, 0), lk = texelFetch(u_look, c, 0);
    float r = length(p);
    // New arrangements sweep in from the centre
    float m = smoothstep(0., 1., u_mix * 1.9 - r / 14. * .9);
    vec4 goal = u_a == u_b ? arrange(u_b, cell, p) : mix(arrange(u_a, cell, p), arrange(u_b, cell, p), m);
    goal.x *= .3 + 2.6 * u_height * (.5 + .6 * energy);

    // The orb presses the floor down; a build-up raises a spire under it; drop and kick send waves outwards
    float ro = length(p - u_orb.xz);
    goal.x *= mix(.35, 1., smoothstep(.4, 2.6, ro));
    float spire = buildup * buildup;
    goal.x = mix(goal.x, floor(exp(-r * .62) * 12.) / 12. * 3.6 + .10 * sin(time * 45. + hash12(cell) * 50.) * spire, spire * .85);
    float kw = u_kick_wave.x, kr = exp(-(r - kw) * (r - kw) * 2.) * u_kick_wave.y * exp(-kw * .17);
    float dr = exp(-(r - u_drop_wave) * (r - u_drop_wave) * .8) * smoothstep(17., 6., u_drop_wave);
    float push = (kr * 26. * u_impact + dr * 95.) * (.75 + .5 * hash12(cell + 9.));
    goal.z += dr * 2.2 + kr * .5 * u_impact; goal.z *= u_glow * 1.8;

    // Springs. Yaw is wrapped to the nearest quarter turn: a square block looks the same
    float yawErr = goal.y - st.z; yawErr -= floor(yawErr / (PI * .5) + .5) * (PI * .5);
    float dt = u_step / 4.;
    for (int i = 0; i < 4; i++) {
        st.y += ((goal.x - st.x) * 130. - st.y * 13. + push) * dt; st.x += st.y * dt;
        st.w += (yawErr * 60. - st.w * 14.) * dt; st.z += st.w * dt; yawErr -= st.w * dt;
    }
    if (st.x < -.3) { st.x = -.3; st.y = abs(st.y) * .3; }
    // Tops lean with the slope of the surface around them
    float hx = texelFetch(u_state, clamp(c + ivec2(1, 0), 0, N - 1), 0).x - texelFetch(u_state, clamp(c - ivec2(1, 0), 0, N - 1), 0).x;
    float hz = texelFetch(u_state, clamp(c + ivec2(0, 1), 0, N - 1), 0).x - texelFetch(u_state, clamp(c - ivec2(0, 1), 0, N - 1), 0).x;
    vec2 lean = clamp(vec2(hx, hz) * .9, -.55, .55) * u_tilt * 1.6;
    lk.xy = mix(lk.xy, lean, 1. - exp(-9. * u_step));
    lk.z = mix(lk.z, goal.z, 1. - exp(-(goal.z > lk.z ? 26. : 6.) * u_step));
    lk.w = mix(lk.w, goal.w, 1. - exp(-5. * u_step));
    o_state = st; o_look = lk;
}
