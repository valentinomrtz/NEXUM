#include "scenes/bunker_common.glsl"
#include "scenes/bunker_haze.glsl"
uniform vec2 u_gobo;      // travel, rotation
in vec2 v_uv; out vec4 o;
void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    float dist = sceneDist(v_uv, ro), end = min(dist, 60.);
    const int N = 40;
    vec3 acc = vec3(0.), back = backColor() * u_back;
    float jit = bayer4(gl_FragCoord.xy);
    for (int i = 0; i < N; i++) {
        float f0 = (float(i) + jit) / float(N), t = end * f0 * (.35 + .65 * f0), dt = end / float(N) * (.35 + 1.3 * f0);
        vec3 p = ro + rd * t;
        float dens = .10 + 1.6 * pow(smoke(p * .05 + vec3(0., -.01, .03) * flow) * smoke(p * .13 + vec3(.02, .015, 0.) * flow) * 2., 1.6);
        dens *= exp(-t * .028);
        vec4 c = u_shadow_mat * vec4(p, 1.); vec3 q = c.xyz / c.w * .5 + .5;
        float lit = all(greaterThan(q.xy, vec2(0.))) && all(lessThan(q.xy, vec2(1.))) ? texture(u_shadow, vec3(q.xy, min(q.z, 1.) - .0006)) : 0.;
        // The panel is a gobo of nested squares: its light arrives as hollow pyramids that travel outwards.
        vec2 gq = rot(u_gobo.y) * (q.xy * 2. - 1.); float gs = max(abs(gq.x), abs(gq.y));
        float slit = smoothstep(.30, .40, abs(fract(gs * 4.5 - u_gobo.x) - .5));
        lit *= .10 + 1.5 * slit;
        vec3 L = u_light - p; float ld = length(L);
        acc += back * lit * dens * dt * phaseHG(dot(rd, L / ld), .55) * u_rays * .12;
        float k = clamp(round((1. - p.z) / 2.), 0., 27.); vec4 g = u_ring[int(k)];
        vec2 lp = vec2(g.x * p.x + g.y * p.y, -g.y * p.x + g.x * p.y);
        float d = segDist(lp, 4.48 * g.z), dz = p.z - 1. + 2. * k;
        acc += ledColor(k) * g.w * dens * dt * u_rays * .016 / (d * d + dz * dz + .12);
    }
    o = vec4(acc, dist);
}
