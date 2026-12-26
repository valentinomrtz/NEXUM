#include "scenes/medusa_body.glsl"
#include "common/pbr.glsl"
in vec3 v_pos, v_n, v_loc; in vec2 v_uv; out vec4 o;
uniform float u_shell;
void main() {
    vec3 V = normalize(g_cam_pos.xyz - v_pos), N = normalize(v_n);
    if (dot(N, V) < 0.) N = -N;
    float nv = dot(N, V), th = v_uv.x, v = v_uv.y, s = u_char.x;
    float rim = pow(1. - nv, 2.6), inner = step(u_shell, .95);
    vec3 skin = mix(g_pal[2].rgb, g_pal[1].rgb, smoothstep(.1, 1., v));

    // jelly body: thicker at grazing angles, lit from the surface above and by the organs inside
    float cells = noise(vec3(v_loc * 7. + s)) * .5 + noise(vec3(v_loc * 17. + s)) * .35;
    float top = sat(N.y * .5 + .5);
    vec3 c = skin * (.05 + .30 * top * top) * (1. + .8 * cells);
    vec3 org = v_loc - vec3(0., .30, 0.);
    c += mix(g_pal[3].rgb, g_pal[2].rgb, .25) * exp(-dot(org, org) * 4.) * (.20 + .55 * bass) * u_glow;
    c += mix(skin, g_pal[4].rgb, .16) * rim * (1.5 + 1.3 * kick) + mix(skin, g_pal[4].rgb, .6) * pow(1. - nv, 8.) * 1.6;
    if (inner < .5) {   // wet highlights
        c += directLight(N, V, normalize(vec3(-.45, .9, .35)), g_pal[4].rgb * 7., vec3(.04), 0., .16);
        c += directLight(N, V, normalize(vec3(.9, .35, -.1)), g_pal[2].rgb * 9., vec3(.04), 0., .3);
    }

    // sixteen radial canals, with the spectrum running from apex to margin
    float k = abs(sin(th * 8.));
    float rib = exp(-pow(k * v * .9 / .055, 2.)) * smoothstep(.10, .3, v);
    float fork = exp(-pow(abs(sin(th * 16. + 3.5 * noise(vec3(th * 2., v * 3., s)) * v)) * v / .10, 2.)) * smoothstep(.55, .95, v);
    float run = hist(.06 + .75 * fract(floor(th * 8. / PI + .5) * .31), v * .16);
    c += mix(mix(g_pal[2].rgb, g_pal[3].rgb, v * v), g_pal[4].rgb, .25 * run) * (rib + .45 * fork) * (.45 + 3.4 * run * run) * u_glow * 1.8;
    // luminous margin with photophores
    float edge = smoothstep(.90, 1., v), dots = pow(.5 + .5 * cos(th * 32.), 10.) * smoothstep(.93, .975, v);
    c += g_pal[3].rgb * (edge * .55 + dots * (1. + 5. * hat + 2. * kick)) * u_glow * 1.3;
    // contraction bands on the inside
    c += skin * inner * (.5 + .5 * sin(v * 46.)) * smoothstep(.45, .8, v) * .12;
    // the drop: a flash front sweeping apex -> margin
    float f = v - u_burst * 1.6;
    c += g_pal[4].rgb * mix(skin, vec3(1.), .4) * exp(-f * f * 70.) * exp(-u_burst * .6) * (.5 + rim * 2. + rib * 3.);

    vec3 R = reflect(-V, N);
    c += sampleEnv(R, .12) * (.035 + .5 * pow(1. - nv, 5.)) * (1. - inner);
    c *= mix(1., .62, inner);
    float a = sat(.16 + .6 * rim + .14 * cells + .3 * edge) * mix(1., .55, inner);
    float z = -(g_view * vec4(v_pos, 1.)).z, cl = clearness(z);
    o = vec4(mix(water(-V) * a, c, cl), a * mix(.6, 1., cl));
}
