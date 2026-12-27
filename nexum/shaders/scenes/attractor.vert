// One camera-facing ribbon per trajectory. Vertices sit on fixed samples; only the light window slides, so nothing shimmers.
#include "common/noise.glsl"
uniform sampler2D u_a, u_b;
uniform int u_strands, u_window, u_steps;
uniform float u_travel, u_blend, u_width, u_pulse, u_scale, u_focus, u_dof, u_wave, u_wave_amp, u_bright;
out vec3 v_col; out float v_x;
float g_bundle;
vec4 path(int i, int line) {
    i = clamp(i, 0, u_steps - 1);
    vec4 a = texelFetch(u_a, ivec2(i, line), 0), b = texelFetch(u_b, ivec2(i, line), 0);
    // Sheets re-weave one after the other, each from its tail to its head
    float s = smoothstep(0., 1., (u_blend * 1.7 - .45 * g_bundle - .25 * float(i) / float(u_steps)));
    vec4 p = mix(a, b, s);
    float mid = 4. * s * (1. - s);
    p.xyz *= 1. - .25 * mid;
    p.xz = rot(mid * .9) * p.xz;
    float r = length(p.xyz), w = exp(-pow((r - u_wave) * 4., 2.)) * u_wave_amp;
    p.xyz *= u_scale * (1. + .13 * w);
    p.xyz += .02 * sin(p.yzx * 3. + flow * vec3(.31, .27, .23));
    return p;
}
void main() {
    int line = gl_InstanceID, bundle = line / u_strands, strand = line - bundle * u_strands;
    g_bundle = hash11(float(bundle) + .37);
    float life = fract(u_travel + float(bundle) * .61803), W = float(u_window);
    float head = life * float(u_steps - u_window);
    int i = int(head) + gl_VertexID / 2;
    vec4 P = path(i, line), Q = path(i + 1, line), O = path(i - 1, line);
    vec4 Nb = path(i, line + (strand + 1 < u_strands ? 1 : -1));
    vec3 p = P.xyz, T = normalize(Q.xyz - O.xyz + 1e-5), across = Nb.xyz - p;

    // Fade: ends of the exposure, birth and death of the sheet, its selvedge
    float x = (float(i) - head) / W;
    float fade = smoothstep(0., .45, x) * smoothstep(1., .93, x) * smoothstep(0., .10, life) * smoothstep(1., .88, life);
    float e = float(strand) / float(u_strands - 1);
    fade *= .35 + .65 * smoothstep(0., .25, min(e, 1. - e)) + 1.6 * step(min(e, 1. - e), .001);
    // A stretched sheet is a thinner sheet
    float gap = length(across - T * dot(across, T));
    fade *= clamp(.014 / (gap + .004), .03, 1.3);

    // Satin: sheen of the sheet and of the thread
    vec3 V = normalize(g_cam_pos.xyz - p), L = normalize(vec3(.5, .8, .45)), H = normalize(L + V);
    vec3 N = normalize(cross(T, across) + 1e-6);
    float sheen = pow(abs(dot(N, H)), 18.) * 1.5 + pow(sqrt(max(1. - pow(dot(T, H), 2.), 0.)), 40.) * .5;

    vec4 c0 = g_viewproj * vec4(p, 1.), c1 = g_viewproj * vec4(p + T * .01, 1.);
    float z = c0.w, near = exp(-1.15 * max(z - u_focus + .6, 0.));
    vec3 col = palCycle(P.w * .80 + .55 * g_bundle + .12 * e + flow * .01);
    col = mix(col, g_pal[1].rgb, .45 * (1. - near)) * (.26 + .75 * sheen) * (.22 + .95 * near);

    // Beats run along the threads
    float q = fract(x * 1.6 - g_beat.z - beatPhase + g_bundle), g = exp(-pow((q - .5) * 13., 2.));
    col += mix(palCycle(P.w * .75 + .22 * g_bundle), g_pal[4].rgb, .30) * g * u_pulse * (.8 + 2.2 * kick + 1.5 * buildup) * near;
    col *= 1. + 3. * exp(-pow((length(p) - u_wave) * 5., 2.)) * u_wave_amp;

    float coc = abs(z - u_focus) / z * u_dof * .030 * g_res.y;
    float w0 = u_width * g_res.y * .0014, w = max(w0, 1.) + min(coc, .03 * g_res.y);
    v_col = col * fade * u_bright * (.55 * u_width * g_res.y * .0014 / w);
    vec2 dir = c1.xy / c1.w - c0.xy / c0.w; dir = normalize(dir * g_res.xy + 1e-6);
    v_x = float(gl_VertexID & 1) * 2. - 1.;
    c0.xy += vec2(-dir.y, dir.x) * v_x * (w + .5) * g_res.zw * c0.w;
    if (z < .15) v_col = vec3(0);
    v_col = min(v_col, vec3(8.)) * smoothstep(.2, .7, z);
    gl_Position = c0;
}
