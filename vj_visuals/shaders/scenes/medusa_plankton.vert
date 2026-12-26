#include "scenes/medusa_common.glsl"
uniform float u_swarm;
out vec4 v_c; out float v_soft;
void main() {
    float id = float(gl_VertexID);
    vec3 h = hash31(id + 1.), box = vec3(15., 9., 13.);
    vec3 p = h * box + vec3(.10 * flow, .16 * flow * (.4 + h.x), 0.) + .6 * vec3(sin(flow * .3 + h.y * 40.), cos(flow * .23 + h.z * 40.), sin(flow * .27 + h.x * 40.));
    p = mod(p, box) - .5 * box + vec3(0., 0., -1.2);
    // the drop's pressure wave shoves everything outwards
    vec3 d = p - u_hero.xyz; float l = length(d), f = l - u_burst * 4.5;
    float push = exp(-f * f * .8) * exp(-u_burst * .9);
    p += d / max(l, .3) * push * .8;
    vec4 cp = g_viewproj * vec4(p, 1.); gl_Position = cp;
    float z = cp.w, k = fract(id * .618034);
    float sz = mix(.010, .034, pow(k, 6.)) * (1. + push * 1.2);
    float blur = abs(z - 6.) / 6. * .028;                         // out-of-focus specks become bokeh
    float px = g_proj[1][1] * resolution.y / max(z, .3) * .5;
    gl_PointSize = clamp((sz + blur) * 2.4 * px, 3., 46. * resolution.y / 1080.);
    float tw = pow(.5 + .5 * sin(flow * (1. + 2. * h.y) + id), 6.);
    float lum = (.35 + 1.6 * tw * (.3 + highs + hat) + 3. * push + 2. * pow(k, 12.)) * sz * sz / ((sz + blur) * (sz + blur));
    vec3 col = mix(pal(h.z), g_pal[4].rgb, .35);
    v_soft = blur / (sz + blur);
    v_c = vec4(col * lum * 1.5 * clearness(z) * smoothstep(.6, 1.6, z) * step(h.y, .25 + u_swarm), 1.);
}
