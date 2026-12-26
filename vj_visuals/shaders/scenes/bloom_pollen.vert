#include "scenes/bloom_common.glsl"
out vec3 v_c;
void main() {
    float id = float(gl_VertexID);
    vec3 h = hash31(id * 1.19 + 1.), g = hash31(id * 2.33 + 5.), p; float b, size = .010 + .016 * g.x * g.x;
    if (gl_VertexID % 7 < 4) {                                                  // burst out of the heart on the drop
        float t = u_drop_age - g.y * .5, f = t / (4. + 3. * g.z);
        vec3 d = normalize(vec3(h.x - .5, .15 + .7 * h.y, h.z - .5));
        p = vec3(0., .5, 0.) + d * (1. - exp(-t * 1.6)) * (1.6 + 3.4 * g.x) + curl(d * 1.6 + t * .16) * .32 * min(t, 3.);
        b = f > 0. && f < 1. ? smoothstep(0., .04, f) * pow(1. - f, 1.3) * 1.2 : 0.;
    } else {                                                                    // always rising from the anthers
        float f = fract(flow * .045 * (.6 + g.x) + h.y);
        float a = h.x * TAU, r = .25 + 1.5 * f * (.3 + h.z);
        p = vec3(sin(a) * r, .8 + f * 2.4, cos(a) * r) + curl(vec3(h.x * 4., f * 1.5, h.z * 4.)) * .5 * f;
        b = smoothstep(0., .1, f) * smoothstep(1., .6, f) * (.2 + .3 * u_hot + 1.6 * hat * step(.75, h.x));
    }
    gl_Position = g_viewproj * vec4(p, 1.);
    float px = size * resolution.y * g_proj[1][1] / max(gl_Position.w, .4);
    gl_PointSize = clamp(px, 1.3, 26.);
    v_c = mix(g_pal[3].rgb, g_pal[4].rgb, g.y) * b * (.3 + u_pollen * 1.4) * smoothstep(.5, 1.5, gl_Position.w) * min(1., px * px * .25);
    if (b < .004 || g.z > .35 + u_pollen * 1.3) gl_Position = vec4(2., 2., 2., 1.);
}
