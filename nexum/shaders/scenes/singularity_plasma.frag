// Baked turbulence in polar coordinates: x = angle (tiles), y = radius.
// r streaks, g billows, b filaments, a dust lanes
#include "common/noise.glsl"
in vec2 v_uv; out vec4 o;
void main() {
    float a = v_uv.x * TAU, r = v_uv.y;
    vec3 c = vec3(cos(a), sin(a), r);
    vec3 w = vec3(fbm(c * vec3(1.6, 1.6, 7.), 3), fbm(c * vec3(1.6, 1.6, 7.) + 40., 3), 0.);
    float rr = r + .045 * w.x;
    float streak = fbm(vec3(c.xy * 2.2, rr * 46.), 4);
    float bill = fbm(vec3(c.xy * 2.6 + w.y, rr * 11.), 4);
    float fil = 1. - abs(noise(vec3(c.xy * 3. + 9. + w.x * 2., rr * 18.))) * 2.4 - .5 * abs(noise(vec3(c.xy * 5. + 3., rr * 41.)));
    float dust = noise(vec3(c.xy * 1.2 + 5., rr * 24.)) + .6 * noise(vec3(c.xy * 3.2, rr * 60.));
    o = vec4(.5 + streak, .5 + bill, sat(fil), .5 + .5 * dust);
}
