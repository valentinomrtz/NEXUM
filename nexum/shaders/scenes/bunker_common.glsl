#include "common/noise.glsl"
#include "common/pbr.glsl"
#include "common/shadow.glsl"
const float FLOOR = -4.1;
uniform vec4 u_ring[28];      // per LED ring: cos, sin, scale, level
uniform float u_back, u_rays, u_tint, u_end;
uniform vec3 u_light;
uniform sampler3D u_smoke;
float smoke(vec3 p) { return texture(u_smoke, p).r; }
vec3 ledColor(float i) {
    vec3 tinted = mod(i, 7.) < 5. ? g_pal[2].rgb : g_pal[3].rgb;
    return mix(g_pal[4].rgb * .8, tinted, sat(u_tint * 1.7));
}
vec3 backColor() { return mix(g_pal[4].rgb * .8, mix(g_pal[2].rgb, g_pal[4].rgb, .30), sat(u_tint * 1.7)); }
float segDist(vec2 p, float s) {            // distance to the outline of a square of half size s
    vec2 q = abs(p); float m = max(q.x, q.y);
    return m < s ? s - m : length(max(q - s, 0.));
}
