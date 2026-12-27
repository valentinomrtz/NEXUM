// u_kind 0: polished floor blended over the mirrored world. 1: back wall with the rose window.
#include "scenes/lasers_common.glsl"
in vec3 v_pos; out vec4 o;
uniform float u_kind;
float ringLine(float r, float at, float w, float aa) { return smoothstep(w + aa, w - aa, abs(r - at)); }
void main() {
    if (u_kind < .5) {
        vec3 E = g_cam_pos.xyz - v_pos; float d = length(E), f = pow(1. - E.y / d, 5.);
        vec2 t = abs(fract(v_pos.xz * .25) - .5) * 4., w = fwidth(v_pos.xz);
        float joint = 1. - smoothstep(0., .03 + max(w.x, w.y), min(2. - t.x, 2. - t.y));
        float worn = texture(u_smoke, vec3(v_pos.xz * .06, .2)).r;
        float F = mix(.22, .85, f) * mix(.65, 1.1, worn) * (1. - .6 * joint);
        o = vec4(g_pal[1].rgb * .006 * worn, 1. - sat(F));
        return;
    }
    if (v_pos.y < 0.) discard;
    vec2 p = (v_pos.xy - vec2(0., 8.2)) / 8.8; float r = length(p), a = atan(p.y, p.x) + .04 * flow;
    float aa = 1.5 * fwidth(r);
    float mask = 1. - smoothstep(1. - aa, 1. + aa, r), lead = 0.;
    // tracery: 12 petals, 24 roundels, rings
    vec2 q12 = r * vec2(cos(mod(a, TAU / 12.) - PI / 12.), sin(mod(a, TAU / 12.) - PI / 12.));
    vec2 q24 = r * vec2(cos(mod(a, TAU / 24.) - PI / 24.), sin(mod(a, TAU / 24.) - PI / 24.));
    float petal = length((q12 - vec2(.47, 0.)) / vec2(.22, .095)), dot24 = length(q24 - vec2(.86, 0.)) / .085;
    float inner = r / .2;
    lead = min(min(petal, dot24), inner);
    float glass = smoothstep(1. + aa * 8., 1. - aa * 8., petal) + smoothstep(1. + aa * 10., 1. - aa * 10., dot24) + smoothstep(1. + aa * 5., 1. - aa * 5., inner);
    float web = ringLine(r, .74, .012, aa) + ringLine(r, .98, .014, aa) + ringLine(r, .235, .012, aa);
    float cell = floor(a / TAU * 12.);
    vec3 col = petal < 1. ? palCycle(.1 + .5 * r + .08 * cell) * (.5 + 1.6 * spec(mod(cell, 6.) / 6. + .05))
             : dot24 < 1. ? palCycle(.65 + .1 * floor(a / TAU * 24.)) * (.35 + 1.3 * smoothstep(.75, 1., fract(a / TAU * 3. - g_beat.y)))
             : g_pal[4].rgb * (.5 + .8 * kick);
    vec3 c = mask * (glass * col * 1.7 + web * g_pal[2].rgb * 1.2) * (.5 + u_amt.w + 1.5 * buildup);
    float glow = exp(-r * 1.1) * (.10 + .15 * bass + .25 * buildup + 1.3 * u_burst);
    c += mix(g_pal[1].rgb, g_pal[2].rgb, .5 + .5 * sin(a * 2.)) * glow * (.4 + texture(u_smoke, v_pos * .04 + vec3(0., -.01, 0.) * flow).r);
    o = vec4(c, 1.);
}
