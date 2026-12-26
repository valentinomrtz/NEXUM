// Background of the particle dissolve: B, with the cells of A that have not taken off yet.
#include "transitions/common.glsl"
#include "transitions/particles.glsl"
void main() {
    vec2 g = floor(v_uv * u_grid), h = hash22(g + u_seed);
    float age = u_t * (1. + LIFE) - launch((g + .5) / u_grid, h.x);
    vec3 b = B(v_uv);
    b *= mix(1., .45 + .55 * smoothstep(0., .35, age), smoothstep(1., .8, u_t));     // the cell opens onto B
    o = vec4(age < 0. ? A(v_uv) : b, 1.);
}
