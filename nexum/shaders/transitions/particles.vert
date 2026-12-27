// One point per cell: takes the colour of A, lifts off, swirls towards the camera and burns out.
#include "common/noise.glsl"
uniform sampler2D u_a;
uniform float u_t, u_aspect, u_seed, u_height;
#include "transitions/particles.glsl"
out vec4 v_col; flat out float v_spin; out float v_age;
void main() {
    vec2 g = vec2(gl_VertexID % int(u_grid.x), gl_VertexID / int(u_grid.x)), uv = (g + .5) / u_grid, h = hash22(g + u_seed);
    float age = (u_t * (1. + LIFE) - launch(uv, h.x)) / (LIFE * mix(.55, 1., h.y));
    if (age <= 0. || age >= 1.) { gl_Position = vec4(9., 9., 9., 1.); gl_PointSize = 0.; return; }
    vec3 p = vec3((uv - .5) * vec2(u_aspect, 1.), 0.);
    vec3 v = vec3(noise(vec3(p.xy * 2.2, u_seed)), noise(vec3(p.xy * 2.2 + 31., u_seed)), 0.);
    float e = age * age;
    p.xy += v.xy * age * .75 + vec2(.42, .20) * e + (h - .5) * age * .26;
    p.xy += .05 * vec2(sin(age * 9. + h.x * TAU), cos(age * 8. + h.y * TAU)) * age;
    p.z = e * (h.y * 1.9 - .55);
    float persp = 1.6 / (1.6 - min(p.z, 1.35));
    gl_Position = vec4(p.xy * persp * 2. / vec2(u_aspect, 1.), 0., 1.);
    gl_PointSize = u_height / u_grid.y * persp * mix(1.15, .25, age);
    vec3 c = textureLod(u_a, uv, 0.).rgb;
    c = mix(c, c * 1.7 + palCycle(h.x * .4 + age * .5) * (.25 + luma(c)), smoothstep(0., .3, age));
    v_col = vec4(c, smoothstep(1., .6, age));
    v_spin = (h.x - .5) * 7. * age; v_age = age;
}
