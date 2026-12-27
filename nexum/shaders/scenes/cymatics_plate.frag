#include "scenes/cymatics_common.glsl"
#include "common/pbr.glsl"
in vec3 v_p, v_n; in float v_rim, v_ang; out vec4 o;
uniform sampler2D u_light;
void main() {
    vec3 V = normalize(g_cam_pos.xyz - v_p);
    vec2 uv = v_p.xz * .5 + .5;
    vec3 f = plate(v_p.xz);
    float r = length(v_p.xz);
    vec3 N = v_rim > .5 ? normalize(v_n) : normalize(vec3(-f.y * u_amp, 1., -f.z * u_amp));
    vec3 steel = mix(vec3(.30, .31, .34), mix(g_pal[1].rgb, g_pal[2].rgb, .5), .3);
    vec3 L = normalize(vec3(-.75, .42, -.6)), L2 = normalize(vec3(.8, .5, .3)), col;
    if (v_rim > .5) {
        col = envLight(N, V, steel, 1., .22, 1.) * .8 + directLight(N, V, L, 2.5 * g_pal[4].rgb, steel, 1., .25);
    } else {
        // Turned metal: concentric grooves stretch every highlight into a radial sweep, like a record
        vec3 T = normalize(cross(N, vec3(v_p.x, 0., v_p.z) + 1e-4));
        float grain = .8 + .35 * noise(vec3(r * 260., 0., 0.)) + .2 * noise(vec3(r * 40., 3., 0.));
        float a1 = dot(T, normalize(L + V)), a2 = dot(T, normalize(L2 + V)), nh = max(dot(N, normalize(L + V)), 0.);
        col = envLight(N, V, steel, 1., .35, 1.) * .10;
        col += grain * steel * mix(g_pal[1].rgb, g_pal[4].rgb, .35) * (1.1 * exp(-a1 * a1 * 90.) * nh + .8 * exp(-a2 * a2 * 60.));
    }
    if (v_rim < .5) {
        vec4 near = textureLod(u_light, uv, 1.5), mid = textureLod(u_light, uv, 3.5), wide = textureLod(u_light, uv, 5.5);
        // The plate mirrors the glowing ridges: sample the light along the reflected slope
        vec2 slip = N.xz * .25 - V.xz * .02;
        vec3 refl = textureLod(u_light, uv + slip, 2.5).rgb;
        col *= 1. - .75 * sat(near.a * .45);
        col += (mid.rgb * .11 + wide.rgb * .15 + refl * .12) * (steel + .25);
        // antinodes heave with the bass
        col += g_pal[1].rgb * .07 * bass * sat(f.x * f.x * 5.) * (1. + 2. * buildup);
    } else {
        // Ring of lights: the live spectrum as radial bars, mirrored left/right
        float t = (r - 1.05) / .105, x = abs(fract(v_ang + .5) * 2. - 1.);
        if (t > -.1) {
            float seg = v_ang * 160., x0 = abs(fract((floor(seg) + .5) / 160. + .5) * 2. - 1.), lit = spec(.03 + .9 * x0);
            float bar = smoothstep(.46, .34, abs(fract(seg) - .5)) * smoothstep(-.02, .02, t) * smoothstep(1., .97, t);
            col = col * .14 + bar * palCycle(x0 * .9 + .05) * (.09 + 4.5 * smoothstep(t - .04, t + .04, lit * 1.05) * (.5 + .8 * t));
        }
    }
    o = vec4(col, 1.);
}
