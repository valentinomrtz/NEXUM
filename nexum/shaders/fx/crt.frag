// Old tube: curved glass, beam scanlines that bloom with brightness, RGB phosphor stripes, a slow roll bar.
#include "fx/common.glsl"
void main() {
    float a = u_amt;
    vec2 q = v_uv * 2. - 1.;
    q *= 1. + a * vec2(.055, .075) * q.yx * q.yx;
    vec2 u = q * .5 + .5;
    float lines = mix(270., 150., a), y = u.y * lines, wob = noise(vec2(floor(y) * .35, time * 9.)) * .0016 * a * (1. + 3. * snare);
    float bleed = .0022 * a;
    u.x += wob;
    vec3 c = vec3(S(u + vec2(bleed, 0.)).r, S(u).g, S(u - vec2(bleed, 0.)).b) * .7
           + (S(u - vec2(bleed * 2., 0.)) + S(u + vec2(bleed * 2., 0.))) * .15;
    float m = max(c.r, max(c.g, c.b)), d = abs(fract(y) - .5) * 2.;
    float beam = exp(-d * d * mix(3.2, .9, sat(m)));           // bright lines get fatter, as on a real tube
    c *= mix(1., beam * 1.65, a * .85);
    vec3 mask = .5 + .5 * cos(TAU * (u.x * u_aspect * lines * 1.0 - vec3(0., .333, .667)));
    c *= mix(vec3(1.), .62 + .76 * mask, a * .5);
    c *= 1. + .16 * a * smoothstep(.35, 0., abs(fract(u.y + time * .09) - .5));
    vec2 b = abs(q);
    float edge = smoothstep(1.005, .985, max(b.x, b.y)), corner = smoothstep(1.02, .93, pow(pow(b.x, 14.) + pow(b.y, 14.), 1. / 14.));
    o = vec4(c * mix(1., edge * corner, smoothstep(0., .2, a)), 1.);
}
