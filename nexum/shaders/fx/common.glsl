// Shared by every FX pass. Lengths are in units of the image height, so looks don't depend on resolution.
#include "common/noise.glsl"
in vec2 v_uv; out vec4 o;
uniform sampler2D u_src;
uniform float u_amt;      // smoothed amount, already pumped by the beat when sync is on
uniform float u_aspect;
uniform float u_step;     // frame duration in 1/60 s, for frame-rate independent feedback
const float PX = 1. / 1080.;

vec2 mirrorUV(vec2 u) { return 1. - abs(mod(u, 2.) - 1.); }
vec3 S(vec2 u) { return textureLod(u_src, mirrorUV(u), 0.).rgb; }
vec2 toP(vec2 u) { return (u - .5) * vec2(u_aspect, 1.); }          // centred, square units
vec2 toUV(vec2 p) { return p / vec2(u_aspect, 1.) + .5; }
float ease(float x) { x = sat(x); return x * x * (3. - 2. * x); }
// Feedback must never store a NaN or an infinity: it would stay on screen for the rest of the night.
vec3 clean(vec3 c) { return any(isnan(c)) || any(isinf(c)) ? vec3(0.) : clamp(c, 0., 64.); }
// Reversible HDR <-> 0..1 so display-style operations (invert, posterize...) keep their highlights.
vec3 squash(vec3 c) { return c / (1. + c); }
vec3 expand(vec3 c) { c = min(c, .97); return c / (1. - c); }

vec3 toLab(vec3 c) {
    vec3 l = vec3(dot(c, vec3(.4122215, .5363325, .0514460)), dot(c, vec3(.2119035, .6806995, .1073970)), dot(c, vec3(.0883025, .2817188, .6299787)));
    l = pow(max(l, 0.), vec3(1. / 3.));
    return vec3(dot(l, vec3(.2104543, .7936178, -.0040720)), dot(l, vec3(1.9779985, -2.4285922, .4505937)), dot(l, vec3(.0259040, .7827718, -.8086758)));
}
vec3 fromLab(vec3 c) {
    vec3 l = vec3(c.x + .3963378 * c.y + .2158038 * c.z, c.x - .1055613 * c.y - .0638542 * c.z, c.x - .0894842 * c.y - 1.2914855 * c.z);
    l = l * l * l;
    vec3 r = vec3(dot(l, vec3(4.0767417, -3.3077116, .2309699)), dot(l, vec3(-1.2684380, 2.6097574, -.3413194)), dot(l, vec3(-.0041961, -.7034186, 1.7076147)));
    float y = max(luma(r), 0.), m = min(r.r, min(r.g, r.b));   // out of gamut: desaturate instead of clipping
    return m < 0. ? y + (r - y) * (y / max(y - m, 1e-6)) : r;
}
vec3 hueRotate(vec3 c, float a) { vec3 l = toLab(c); l.yz = rot(a) * l.yz; return fromLab(l); }
