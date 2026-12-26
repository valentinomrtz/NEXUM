// Shared by every transition. Contract: u_t = 0 is exactly A, u_t = 1 is exactly B, HDR in and out.
#include "common/noise.glsl"
in vec2 v_uv; out vec4 o;
uniform sampler2D u_a, u_b;
uniform float u_t, u_aspect, u_seed;     // eased progress; u_seed changes every time a transition starts
vec2 mirrorUV(vec2 u) { return 1. - abs(mod(u, 2.) - 1.); }
vec3 A(vec2 u) { return textureLod(u_a, mirrorUV(u), 0.).rgb; }
vec3 B(vec2 u) { return textureLod(u_b, mirrorUV(u), 0.).rgb; }
vec2 toP(vec2 u) { return (u - .5) * vec2(u_aspect, 1.); }
vec2 toUV(vec2 p) { return p / vec2(u_aspect, 1.) + .5; }
float ease(float x) { x = sat(x); return x * x * (3. - 2. * x); }
float bell(float x) { return 4. * x * (1. - x); }          // 0 at both ends, 1 in the middle
