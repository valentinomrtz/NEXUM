// Data corruption: slices jump sideways and some blocks stop refreshing and drag the old picture along (datamosh).
#include "fx/common.glsl"
uniform sampler2D u_prev;
uniform float u_seed, u_hit;
void main() {
    float act = u_amt * (.22 + .78 * u_hit);
    vec2 p = v_uv;
    // horizontal slices, two scales
    float r1 = floor(p.y * 9. + hash11(u_seed) * 5.), r2 = floor(p.y * 46.);
    float s1 = hash12(vec2(r1, u_seed)), s2 = hash12(vec2(r2, u_seed + 7.));
    float shift = (s1 < act * .55 ? hash12(vec2(r1, u_seed + 3.)) - .5 : 0.) * .34 * act
                + (s2 < act * .40 ? hash12(vec2(r2, u_seed + 5.)) - .5 : 0.) * .14 * act;
    float ca = (.003 + .055 * abs(shift)) * act * 2.;
    vec2 u = p + vec2(shift, 0.);
    vec3 c = vec3(S(u + vec2(ca, 0.)).r, S(u).g, S(u - vec2(ca, 0.)).b);
    // blocks: a quarter of the coarse ones split in four
    vec2 n = floor(vec2(9. * u_aspect, 9.)), id = floor(p * n);
    if (hash12(id + u_seed) < .45) { n *= 2.; id = floor(p * n) + 40.; }
    vec3 h = vec3(hash12(id + u_seed * 1.7), hash22(id + u_seed * 2.3));
    if (h.x < act * .50) {
        vec2 mv = (h.yz - .5) * vec2(.030, .010) * u_step;
        vec3 old = clean(textureLod(u_prev, mirrorUV(p + mv), 0.).rgb);
        float keep = pow(.93, u_step);
        c = mix(c, old, keep);
        if (h.x < act * .06) c = palCycle(h.y) * (luma(c) * 1.6 + .15);   // a few blocks lose their colour data
    }
    o = vec4(clean(c), 1.);
}
