#include "common/noise.glsl"
in vec2 v_uv; out vec4 o;
void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    vec2 q = (v_uv - .5) * vec2(g_res.x / g_res.y, 1.);
    float d = length(q * vec2(.75, 1.));
    vec3 c = mix(g_pal[1].rgb, g_pal[2].rgb, sat(.5 + q.x * .7)) * .20 * exp(-d * d * 5.) * (.8 + .4 * bass + 1.2 * drop);
    c += g_pal[1].rgb * .035 + g_pal[0].rgb;
    c *= .7 + .6 * noise(rd * 3. + vec3(0., flow * .04, 0.));
    o = vec4(max(c, 0.), 1.);
}
