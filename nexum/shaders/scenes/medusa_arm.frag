#include "scenes/medusa_body.glsl"
in vec3 v_pos, v_n; in vec2 v_uv; flat in float v_id; out vec4 o;
void main() {
    vec3 V = normalize(g_cam_pos.xyz - v_pos), N = normalize(v_n);
    float nv = abs(dot(N, V)), s = v_uv.x, e = abs(v_uv.y);
    vec3 skin = mix(g_pal[3].rgb, g_pal[2].rgb, smoothstep(0., .8, s));
    float run = hist(.1 + .13 * v_id, s * .34);
    vec3 c = skin * (.10 + .55 * pow(1. - nv, 2.) + .16 * sat(abs(N.y)));
    c += mix(skin, g_pal[4].rgb, .5) * smoothstep(.72, 1., e) * (.22 + 2.2 * run * run) * u_glow;
    c += skin * exp(-e * e * 30.) * (.35 + 2.2 * run * run) * u_glow;
    float f = s - u_burst * .75 + .25; c += mix(skin, g_pal[4].rgb, .25) * exp(-f * f * 60.) * exp(-u_burst * .5) * (.5 + 2. * pow(1. - nv, 2.));
    float fade = (1. - smoothstep(.72, 1., s)) * smoothstep(0., .05, s), cl = clearness(-(g_view * vec4(v_pos, 1.)).z);
    o = vec4(c, .30 + .35 * smoothstep(.6, 1., e)) * fade * cl;
}
