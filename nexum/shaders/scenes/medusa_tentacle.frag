#include "scenes/medusa_body.glsl"
in vec2 v_uv; in float v_z; flat in float v_id; out vec4 o;
void main() {
    float s = v_uv.x, w = v_uv.y, id = fract(v_id * .618);
    // each strand carries one band of the spectrum, travelling down as it ages
    float run = hist(.05 + .9 * id, s * .36), core = exp(-w * w * 7.);
    float beads = .5 + .5 * pow(.5 + .5 * sin(s * 150. + v_id * 2.), 4.);
    vec3 skin = mix(g_pal[2].rgb, pal(id), .7);
    vec3 c = skin * (.10 + .10 * (1. - abs(w)));
    c += mix(skin, g_pal[4].rgb, .45 * run) * core * beads * (.16 + 7. * run * run * run) * u_glow;
    // hats: sparks that run down every strand
    float hi = hist(.85, s * .30 + .04 * id); c += mix(skin, g_pal[4].rgb, .55) * core * hi * hi * hi * 7. * u_glow;
    float f = s - u_burst * .75 + .35; c += mix(skin, g_pal[4].rgb, .4) * core * exp(-f * f * 60.) * exp(-u_burst * .5) * 2.5;
    float a = (1. - smoothstep(.55, 1., s)) * (1. - w * w) * clearness(v_z);
    o = vec4(c * a, a * .18);
}
