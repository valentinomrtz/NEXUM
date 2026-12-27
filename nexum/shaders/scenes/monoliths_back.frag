#include "common/noise.glsl"
#include "scenes/monoliths_light.glsl"
in vec2 v_uv; out vec4 o;
void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    float d = length(cross(rd, u_orb - ro));
    o = vec4(horizonColor(rd) + orbColor() * .12 * exp(-d * .9), 1.);
}
