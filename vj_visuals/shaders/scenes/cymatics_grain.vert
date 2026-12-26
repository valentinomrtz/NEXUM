#include "scenes/cymatics_common.glsl"
#include "common/env.glsl"
#include "scenes/cymatics_look.glsl"
uniform sampler2D u_pos, u_vel;
uniform int u_side;
uniform float u_grain, u_sparkle;
flat out vec3 v_col; flat out float v_size;
void main() {
    ivec2 id = ivec2(gl_VertexID % u_side, gl_VertexID / u_side);
    vec4 P = texelFetch(u_pos, id, 0);
    vec3 p = P.xyz, f = plate(p.xz);
    float fid = float(gl_VertexID), h = p.y - plateY(f);
    vec3 rnd = hash31(fid) * 2. - 1.;

    // Ridge slope + a random facet that tumbles while the grain moves
    float d = nodeDist(f);
    vec2 g = f.yz / max(length(f.yz), 1e-3);
    vec3 N = normalize(vec3(g.x * sign(d) * min(abs(d) / RIDGE, 1.), .8, g.y * sign(d) * min(abs(d) / RIDGE, 1.)));
    float tum = P.w * time * 9.;
    vec3 facet = normalize(N + 1.1 * vec3(sin(rnd.x * 9. + tum), rnd.y * .5, cos(rnd.z * 9. + tum * 1.3)));
    vec3 V = normalize(g_cam_pos.xyz - p);
    vec3 L = normalize(vec3(-.75, .42, -.6)), L2 = normalize(vec3(.8, .5, .3));
    vec3 base = grainColor(p, P.w, fid);
    vec3 Nl = normalize(mix(N, facet, .45));
    vec3 c = base * (.28 + 1.5 * max(dot(Nl, L), 0.) + .5 * max(dot(Nl, L2), 0.));
    float gl = pow(max(dot(facet, normalize(L + V)), 0.), 90.) + pow(max(dot(facet, normalize(L2 + V)), 0.), 90.);
    c += mix(base, g_pal[4].rgb, .6) * gl * (3. + 14. * hat) * u_sparkle * 1.6;
    c += base * (1.2 * P.w + .5 * kick * smoothstep(.0, .05, h));
    #ifdef MIRROR
    p.y = 2. * plateY(f) - p.y;
    vec3 cam = g_cam_pos.xyz;
    vec3 hit = cam + (p - cam) * cam.y / max(cam.y - p.y, 1e-3);
    float fr = .12 + .88 * pow(1. - V.y, 4.);
    c *= fr * 1.6 * smoothstep(.98, .9, length(hit.xz)) * smoothstep(.004, .03, h) * exp(-h * 1.5);
    #endif
    gl_Position = g_viewproj * vec4(p, 1.);
    float px = g_res.y * g_proj[1][1] * .5 / gl_Position.w;
    float s = .0052 * u_grain * (.6 + .8 * hash11(fid + .5)) * px;
    v_size = s;
    #ifdef MIRROR
    s *= 1.7; if (h < .004) gl_Position = vec4(2, 2, 2, 1);
    #endif
    gl_PointSize = max(s, 1.);
    v_col = min(c * min(1., s * s), vec3(40.));
}
