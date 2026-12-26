#include "scenes/bunker_common.glsl"
#include "scenes/bunker_haze.glsl"
uniform vec2 u_gobo;      // travel, rotation
in vec2 v_uv; out vec4 o;
void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    float dist = sceneDist(v_uv, ro), end = min(dist, 60.);
    const int N = 40;
    vec3 acc = vec3(0.), back = mix(g_pal[4].rgb * .8, mix(g_pal[2].rgb, g_pal[4].rgb, .07), sat(u_tint * 1.7)) * u_back;
    float jit = bayer4(gl_FragCoord.xy);
    for (int i = 0; i < N; i++) {
        float f0 = (float(i) + jit) / float(N), t = end * f0 * (.35 + .65 * f0), dt = end / float(N) * (.35 + 1.3 * f0);
        vec3 p = ro + rd * t;
        float dens = .06 + 1.6 * pow(smoke(p * .05 + vec3(0., -.01, .03) * flow) * smoke(p * .13 + vec3(.02, .015, 0.) * flow) * 2., 1.6);
        dens *= exp(-t * .026) * (.25 + .75 * smoothstep(1., 9., t));
        vec4 c = u_shadow_mat * vec4(p, 1.); vec3 q = c.xyz / c.w * .5 + .5;
        float lit = all(greaterThan(q.xy, vec2(0.))) && all(lessThan(q.xy, vec2(1.))) ? texture(u_shadow, vec3(q.xy, min(q.z, 1.) - .0006)) : 0.;
        // A slotted wheel turns in front of the panel: hard blades of light, fourfold like the architecture.
        vec2 gq = q.xy * 2. - 1.; float ga = atan(gq.y, gq.x) / TAU + u_gobo.y;
        float gr = length(gq), edge = .02 / max(gr, .05);
        float slit = smoothstep(.25 - edge, .25 + edge, abs(fract(ga * 16.) - .5)) * mix(.12, 1., step(.5, fract(ga * 4. + u_gobo.x)));
        lit *= .015 + 2.6 * mix(.6, slit, smoothstep(.03, .12, gr));
        vec3 L = u_light - p; float ld = length(L);
        acc += back * lit * dens * dt * phaseHG(dot(rd, L / ld), .55) * u_rays * .15;
        float k = clamp(round((1. - p.z) / 2.), 0., 27.); vec4 g = u_ring[int(k)];
        vec2 lp = vec2(g.x * p.x + g.y * p.y, -g.y * p.x + g.x * p.y);
        float d = segDist(lp, 4.48 * g.z), dz = p.z - 1. + 2. * k;
        acc += ledColor(k) * g.w * dens * dt * u_rays * .011 / (d * d + dz * dz + .12);
    }
    o = vec4(acc, dist);
}
