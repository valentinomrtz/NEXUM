// The first u_glints points are star glints on the crystal tips, the rest glitter hanging in the air.
#include "common/noise.glsl"
uniform sampler2D u_solids;
uniform mat4 u_model;
uniform int u_glints;
uniform float u_burst, u_flash;
out vec3 v_c; flat out float v_star;
void main() {
    float i = float(gl_VertexID);
    v_star = gl_VertexID < u_glints ? 1. : 0.;
    if (v_star > .5) {
        vec3 a = texelFetch(u_solids, ivec2(20, gl_VertexID), 0).xyz, b = texelFetch(u_solids, ivec2(21, gl_VertexID), 0).xyz;
        vec4 w = u_model * vec4(b + normalize(b - a) * (-.02 + .20 * spec(.04 + .88 * fract(i * .618))) * (gl_VertexID == 0 ? .5 : 1.), 1.);
        w.xyz += normalize(g_cam_pos.xyz - w.xyz) * .15;
        gl_Position = g_viewproj * w;
        float on = smoothstep(.45, .95, hash12(vec2(i, floor(g_beat.z)))) * exp(-beatPhase * 3.) * (.25 + highs) + .5 * step(i, .5) * kick;
        v_c = mix(pal(fract(i * .37)), g_pal[4].rgb, .6) * on * 5. * (1. - sat(u_burst * 4.));
        gl_PointSize = g_res.y * .16 * (.5 + .5 * on);
        return;
    }
    vec3 h = hash31(i + 5.), q = hash31(i * 1.7 + 90.);
    float a = h.x * TAU + flow * (.03 + .08 * h.y), r = mix(1.4, 5.5, sqrt(q.x)) * (1. + .35 * u_burst);
    vec3 p = vec3(cos(a) * r, (h.z - .5) * 5. + .4 * sin(flow * .3 + i), sin(a) * r);
    gl_Position = g_viewproj * vec4(p, 1.);
    float tw = pow(.5 + .5 * sin(time * (1. + 3. * q.y) + i), 6.);
    v_c = mix(pal(q.z), g_pal[4].rgb, .3) * (tw * (.5 + 2.5 * hat) + .25 + 2. * u_flash) * 2.2;
    float s = (.016 + .03 * q.z * q.z) * g_proj[1][1] * g_res.y / gl_Position.w;
    gl_PointSize = max(s, 4.); v_c *= min(1., s * s / 16.);
}
