#include "scenes/medusa_common.glsl"
in vec2 v_uv; out vec4 o;
void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    vec3 c = water(rd);
    // shafts of light fanning out from a sun above the surface
    vec3 S = normalize(vec3(-.35, 1., -.55)), x = normalize(cross(S, vec3(0, 0, 1))), y = cross(S, x);
    vec2 q = vec2(dot(rd, x), dot(rd, y)); float r = length(q), a = atan(q.y, q.x);
    float g = noise(vec3(cos(a) * 6., sin(a) * 6., flow * .10)) + .6 * noise(vec3(cos(a) * 15., sin(a) * 15., flow * .17 + 4.));
    float shaft = smoothstep(-.05, .75, g) * exp(-r * 1.1) * smoothstep(-.75, .35, rd.y);
    vec3 sun = mix(mix(g_pal[1].rgb, g_pal[2].rgb, .35), g_pal[4].rgb, .22);     // stays close to the water hue
    c += sun * shaft * (1.0 + 1.4 * energy) * u_rays;
    c += sun * exp(-r * 3.2) * .9 * u_rays;
    // soft light pool behind the hero so the bell separates from the water
    float h = dot(rd, normalize(u_hero.xyz - ro));
    c += mix(g_pal[1].rgb, g_pal[2].rgb, .15) * (exp((h - 1.) * 26.) * (.22 + .30 * kick) + exp((h - 1.) * 5.) * .10);
    c *= 1. - .3 * buildup;
    // the drop sends a ring of light through the water
    float ang = acos(clamp(h, -1., 1.)), f = ang - u_burst * .55;
    c += sun * exp(-f * f * 90.) * exp(-u_burst * 1.8) * 1.5;
    o = vec4(c, 1.);
}
