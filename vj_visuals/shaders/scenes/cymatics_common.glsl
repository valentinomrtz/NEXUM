#include "common/noise.glsl"
uniform sampler2D u_field;
uniform float u_amp;
vec3 plate(vec2 xz) { return textureLod(u_field, xz * .5 + .5, 0.).xyz; }
float plateY(vec3 f) { return f.x * u_amp; }
const float RIDGE = .013;            // half width of a ridge of sand
// Signed distance (plate units) to the closest nodal line, first order.
float nodeDist(vec3 f) { return clamp(f.x / max(length(f.yz), .35), -.2, .2); }
