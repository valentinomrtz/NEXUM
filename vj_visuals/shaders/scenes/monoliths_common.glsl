#include "common/noise.glsl"
const int   N = 72;
const float PITCH = .38;
uniform sampler2D u_state;    // top height, velocity, yaw, yaw velocity
uniform sampler2D u_look;     // top slope x, z, glow, hue
uniform sampler2D u_soft;     // blurred: light spilled by lit blocks (rgb), mean height (a)
vec2 cellPos(vec2 cell) { return (cell - float(N) * .5 + .5) * PITCH; }
vec2 fieldUV(vec2 xz) { return xz / (PITCH * float(N)) + .5; }
vec3 glowColor(float hue) { return pal(hue) * 1.1; }
