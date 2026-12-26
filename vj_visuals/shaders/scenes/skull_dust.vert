#include "scenes/skull_common.glsl"
uniform sampler2D u_seeds;
out vec3 v_c;
void main() {
    vec4 s = texelFetch(u_seeds, ivec2(gl_VertexID % 128, gl_VertexID / 128), 0);
    vec3 h = hash31(float(gl_VertexID) * 1.37);
    bool spark = gl_VertexID % 3 != 0;
    vec3 p; float b;
    if (spark) {                                                       // blown out of the bone on the drop
        float e = 1. - exp(-u_age * (1.2 + 3. * h.x));
        vec3 d = normalize(s.xyz + (h - .5) * .5);
        p = (u_head * vec4(s.xyz, 1.)).xyz + d * e * (.6 + 2.6 * h.y * h.y);
        p += curl(p * .9 + flow * .1) * .22 * u_age * e;
        b = exp(-u_age * (.7 + h.z)) * smoothstep(0., .05, u_age) * 5. * u_shatter;
    } else {                                                           // drifting ambient dust, near and far
        p = (h - .5) * vec3(7., 4.5, 6.) + vec3(0., 0., .6);
        p += .5 * curl(p * .35 + vec3(0., flow * .06, 0.));
        p.y = mod(p.y + flow * .08 * (.4 + h.x) + 2.5, 5.) - 2.5;
        b = (.10 + .9 * hat * step(.8, h.z) + .3 * u_peak) * (.3 + h.x);
    }
    gl_Position = g_viewproj * vec4(p, 1.);
    float px = (spark ? .010 : .012) * (.4 + h.y) * resolution.y * g_proj[1][1] / max(gl_Position.w, .3) * .5;
    gl_PointSize = b < .01 ? 0. : clamp(px, 1.2, 14.);
    if (b < .01) gl_Position = vec4(2., 2., 2., 1.);
    v_c = pal(h.z) * b * min(1., 4. / max(px * px * .3, 1.));
}
