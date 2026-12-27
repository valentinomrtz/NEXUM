#include "scenes/crystal_light.glsl"
#include "common/noise.glsl"
in vec2 v_uv; out vec4 o;
void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    vec3 c = room(rd);
    // light shafts fanning out from behind the cluster
    vec2 p = (v_uv - vec2(.5, .47)) * vec2(g_res.x * g_res.w, 1.);
    float r = length(p); vec2 q = p / max(r, 1e-3);
    float sh = noise(vec3(q * 3.2, flow * .10)) + .6 * noise(vec3(q * 7.5 + 4., flow * .16));
    c *= 1. + sat(sh * 1.4) * smoothstep(.05, .5, r) * (.9 + .8 * kick);
    c *= mix(1.05, .22, smoothstep(.10, .80, r));
    c *= .82 + .36 * fbm(rd * 2.4 + vec3(0., flow * .04, 0.), 3);
    o = vec4(c, 1.);
}
