// Metamorphosis: two eye-aligned faces melting into each other through a liquid warp,
// recoloured through the palette, with feedback trails. Output: linear HDR.
#include "common/noise.glsl"
in vec2 v_uv; out vec4 o;
uniform sampler2D u_a, u_b, u_prev;
uniform float u_m, u_melt, u_trip, u_hue, u_kick, u_flash, u_mirror, u_zoom, u_spin, u_real, u_hat, u_trails;

vec3 face(sampler2D t, vec2 uv) {
    vec2 m = 1. - abs(1. - mod(uv, 2.));             // mirrored repeat beyond the photo
    m.y = 1. - m.y;                                  // photos are stored top row first
    return pow(textureLod(t, m, 0.).rgb, vec3(2.2)); // sRGB photo -> linear
}

// The two faces, warped toward each other and dissolved through organic noise.
vec3 morph(vec2 uv, vec2 w, float n) {
    float amp = .16 * u_melt;
    vec3 a = face(u_a, uv + w * amp * u_m);
    vec3 b = face(u_b, uv - w * amp * (1. - u_m));
    float edge = u_m * 1.5 - .25;                    // the dissolve front sweeps through the noise
    return mix(a, b, smoothstep(n - .18, n + .18, edge));
}

void main() {
    float aspect = g_res.x * g_res.w;
    vec2 p = (v_uv - .5) * vec2(aspect, 1.);
    p = rot(u_spin) * p / u_zoom;
    float r = length(p);
    p += p * .025 * sin(r * 18. - flow * 1.3) * (.3 + bass);           // slow liquid breathing

    float t = flow * .05;
    vec2 w = vec2(fbm(vec3(p * 2.1, t), 3), fbm(vec3(p * 2.1 + 7.3, t + 3.), 3));
    w += .35 * vec2(-p.y, p.x) * sin(t * 2. + r * 4.);                 // a slow swirl
    float n = fbm(vec3(p * 2.7 + 11., t * .8), 4) * .9 + .5;

    vec2 uv = p / .94 + .5;                                            // the face fills the height
    vec3 col = morph(uv, w, n);
    if (u_mirror > .01)                                                // left-right symmetric ghost
        col = mix(col, morph(vec2(1. - uv.x, uv.y), w * vec2(-1., 1.), n), u_mirror * .5);

    // Inside an oval the face; around it its own mirrored echoes, dimmer and tinted.
    float oval = length((uv - vec2(.5, .47)) * vec2(1., .82));
    float inside = smoothstep(.66, .42, oval);
    float L = luma(col);

    // Psychedelia: luminance becomes flowing palette bands, with bright contour lines.
    float phase = L * 2.6 + u_hue + .25 * w.x;
    vec3 bands = palCycle(phase) * (.12 + 1.5 * pow(L, 1.25));
    float c = abs(fract(L * 5. - u_hue * 3. + .4 * w.y) - .5);
    float line = smoothstep(.07, .0, c) * (.5 + .8 * u_hat);
    vec3 trip = mix(col, bands, .9) + line * pal(fract(phase + .5) * .8 + .2) * 1.4;
    col = mix(col * .9, trip, mix(.25 + .75 * u_trip, 1., 1. - inside));
    col *= mix(.16 + .12 * u_trip, 1., inside);      // the echoes stay well below the face
    col += g_pal[0].rgb * .12 * (1. - inside);

    col *= 1. + .3 * u_kick;
    col += pal(.9) * u_flash * .6 * inside;

    // Feedback trails: the last frame, slightly zoomed and turned, never brighter than it was.
    vec2 q = (v_uv - .5) * rot(.003 + .004 * u_trip) / 1.008 + .5;
    vec3 prev = textureLod(u_prev, q, 0.).rgb;
    col = max(col, prev * (.5 + .42 * u_trails) * step(.01, u_trails) * mix(.8, 1., inside));
    o = vec4(min(col, vec3(12.)), 1.);
}
