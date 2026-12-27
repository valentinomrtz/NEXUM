// Pixel-sort melt: bright pixels run down in strands and cover whatever is darker than them.
#include "fx/common.glsl"
uniform sampler2D u_prev;
void main() {
    vec2 sz = vec2(textureSize(u_src, 0));
    float strand = max(1., floor(sz.y / 360.)), col = floor(gl_FragCoord.x / strand);
    float h = hash11(col * 1.37), g = .5 + .5 * noise(vec2(col * strand / sz.y * 9., flow * .25));
    float v = (3. + 13. * h * h) * sz.y * PX * u_step * (.6 + .8 * u_amt + kick * u_amt);
    vec3 c = clean(S(v_uv));
    vec3 old = textureLod(u_prev, v_uv + vec2(0., floor(v + .5) / sz.y), 0.).rgb;
    if (v_uv.y + v / sz.y > 1.) old = vec3(0.);
    old = clean(old) * exp(-u_step / mix(4., 40., u_amt * u_amt) * mix(2.2, .6, g));
    float lc = luma(c), lo = luma(old), gate = mix(.9, .10, sqrt(u_amt));      // only the highlights run at first
    float w = smoothstep(lc * 1.02, lc * 1.25 + .01, lo) * smoothstep(gate * .25, gate * .6, lo);
    o = vec4(mix(c, old, w * smoothstep(0., .1, u_amt)), 1.);
}
