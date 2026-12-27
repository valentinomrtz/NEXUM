#include "common/noise.glsl"
#include "scenes/reactor_common.glsl"
// Lightning from the core to the inner rings: camera-facing ribbons, re-struck on every kick/snare
out vec2 v_uv; out float v_a;
vec3 bolt(float t, float id, float strike) {
    vec3 r = hash33(vec3(id, strike, 3.)) * 2. - 1.;
    vec3 d = normalize(r + 1e-3), e = normalize(cross(d, vec3(.3, .8, .5)));
    vec3 p = normalize(mix(d, normalize(d + e * .9), t)) * mix(CORE_R, 1.55 + u_open * .9 + .8 * hash11(id), t);
    float amp = sin(t * PI) * .22;
    return p + amp * vec3(noise(vec3(t * 5., id * 7., time * 5.)), noise(vec3(t * 5., id * 9. + 3., time * 5.)), noise(vec3(t * 5., id * 5. - 8., time * 5.)))
             + amp * .35 * vec3(noise(vec3(t * 19., id, time * 9.)), noise(vec3(t * 19., id + 5., time * 9.)), 0.);
}
void main() {
    float id = float(gl_InstanceID), t = float(gl_VertexID / 2) / 63., side = float(gl_VertexID % 2) * 2. - 1.;
    float strike = g_beat.z + floor(id / 3.);
    vec3 a = bolt(t, id, strike), b = bolt(t + .01, id, strike);
    vec3 s = normalize(cross(b - a, g_cam_pos.xyz - a));
    v_uv = vec2(t, side);
    v_a = (u_kick * .8 + snare * .5 + 1.2 * drop + .5 * buildup) * step(hash11(id + strike * 3.1), .35 + .6 * drop + .3 * energy);
    gl_Position = v_a < .03 ? vec4(2., 2., 2., 1.) : g_viewproj * vec4(a + s * side * .035, 1.);
}
