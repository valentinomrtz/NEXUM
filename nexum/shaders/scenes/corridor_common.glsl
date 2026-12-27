#include "common/noise.glsl"
uniform vec2 u_shock;      // distance, strength
uniform float u_dist, u_beat, u_level, u_warp, u_curve, u_spin, u_pulse, u_haze, u_wet, u_streaks, u_wrap;
const float AP = 6., DECK = -4., SEG = 8., SPACING = 56.;   // apothem, deck height, segment, metres between pulses
// Tunnel centre line at distance s; periods divide the pattern length so it wraps seamlessly
vec3 path(float s) {
    float a = s * TAU / u_wrap;
    return vec3(17. * sin(a * 16.) + 7. * sin(a * 29. + 1.), 9. * sin(a * 13. + 2.) + 4. * sin(a * 31.), .75 * sin(a * 11.)) * 2. * u_curve;
}
// Straight tunnel -> what the camera sees: rides the tangent, so nearby geometry is undistorted
vec3 bend(vec3 p) {
    float d = -p.z, e = .5;
    vec3 a = path(u_dist), t = (path(u_dist + e) - path(u_dist - e)) / (2. * e), o = path(u_dist + d) - a - t * d;
    p.xy = p.xy * rot(o.z * .6) + o.xy;
    return p;
}
vec3 hazeColor() { return mix(g_pal[1].rgb, g_pal[3].rgb, .3 * smoothstep(-.3, .3, sin(flow * .11))); }
// Pulse train: crests one beat apart, running at the camera and arriving on the beat. x = brightness, y = crest number
vec2 pulseAt(float d) {
    float x = d / SPACING + u_beat, f = fract(x), n = floor(x);
    float p = exp(-f * SPACING / 7.) * smoothstep(0., .02, f) + exp(-(1. - f) * SPACING / 1.2);
    if (f > .5 && (1. - f) * SPACING < 4.) n += 1.;
    p += u_shock.y * exp(-(d - u_shock.x) * (d - u_shock.x) / 81.) * 3.;      // the drop: one huge wave
    return vec2(p * u_pulse * 2.4 * u_level * (mod(n, 4.) < .5 ? 1.5 : .8), n);
}
vec3 pulseColor(float n) { return mod(n, 4.) < .5 ? mix(g_pal[3].rgb, g_pal[4].rgb, .35) : (mod(n, 2.) < .5 ? g_pal[1].rgb : g_pal[2].rgb); }
vec3 pulseLight(float d) { vec2 p = pulseAt(d); return pulseColor(p.y) * p.x; }
// Emission of the corner light lines (id 0..1) and of the frame lights at tunnel distance s
vec3 stripGlow(float d, float id) {
    float seg = floor((u_dist + d) / SEG);
    float on = .25 + .75 * step(.3, hash12(vec2(mod(seg, 768.), floor(id * 8.) * 3.1)));
    float sp = spec(.08 + .8 * id);
    return palCycle(id * .5 + seg / 24.) * on * (.35 + 2.2 * sp * sp) * (.5 + u_level) + pulseLight(d) * 2.;
}
vec3 frameGlow(float d) {
    float seg = floor((u_dist + d) / SEG + .5);
    float gate = step(mod(seg, 6.), .5);
    return palCycle(floor(seg / 6.) * .23 + .1) * (gate * 1.6 + .25) * (.55 + .5 * bass + .8 * gate * kick) + pulseLight(d) * (2. + gate);
}
// Haze colour towards the light at the end of the tunnel
vec3 farLight(float k) { return hazeColor() * (.30 + 1.1 * k) * (.7 + .5 * bass + .8 * buildup) + mix(g_pal[2].rgb, g_pal[4].rgb, .5) * k * k * (.9 + .6 * kick); }
