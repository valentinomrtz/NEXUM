// Prepended to every shader. One uniform block, refreshed once per scene.
layout(std140) uniform Globals {
    vec4 g_res;        // width, height, 1/width, 1/height of the render target
    vec4 g_time;       // seconds, dt, flow time, frame index
    vec4 g_bands;      // bass, lowmid, mid, high          (smooth 0..1)
    vec4 g_hits;       // kick, snare, hat, drop           (1 on hit, decays)
    vec4 g_beat;       // beat phase, bar phase, beat count, bpm
    vec4 g_energy;     // level, energy, buildup, phrase phase
    vec4 g_pal[5];     // palette, linear RGB: 0 dark, 1 primary, 2 secondary, 3 accent, 4 highlight
    vec4 g_cam_pos;    // xyz
    vec4 g_misc;       // intensity knob, env intensity, near, far
    mat4 g_view, g_proj, g_viewproj, g_inv_viewproj, g_prev_viewproj;
};
uniform sampler2D u_audio;    // row 0.25: spectrum (128 log bands), row 0.75: waveform remapped to 0..1
uniform sampler2D u_history;  // spectrum over time; y = age 0 (now) .. 1 (oldest, ~4 s)

#define PI  3.14159265359
#define TAU 6.28318530718
#define time      g_time.x
#define dtime     g_time.y
#define flow      g_time.z      // musical motion time: use this for movement
#define resolution g_res.xy
#define bass      g_bands.x
#define lowmid    g_bands.y
#define mids      g_bands.z
#define highs     g_bands.w
#define kick      g_hits.x
#define snare     g_hits.y
#define hat       g_hits.z
#define drop      g_hits.w
#define beatPhase g_beat.x
#define barPhase  g_beat.y
#define energy    g_energy.y
#define buildup   g_energy.z

float spec(float x)              { return textureLod(u_audio, vec2(clamp(x, .004, .996), .25), 0.).r; }
float wave(float x)              { return textureLod(u_audio, vec2(clamp(x, .001, .999), .75), 0.).r * 2. - 1.; }
float hist(float x, float age)   { return textureLod(u_history, vec2(clamp(x, .004, .996), clamp(age, .002, .998)), 0.).r; }
float sat(float x) { return clamp(x, 0., 1.); }
vec3  sat3(vec3 x) { return clamp(x, 0., 1.); }
mat2  rot(float a) { float c = cos(a), s = sin(a); return mat2(c, -s, s, c); }
float luma(vec3 c) { return dot(c, vec3(.2126, .7152, .0722)); }

// Smooth ramp through the palette's lit colours: 0 primary .. 1 highlight-ish accent, wraps nicely with fract/triangle.
vec3 pal(float t) {
    t = clamp(t, 0., 1.) * 3.;
    vec3 c = mix(g_pal[1].rgb, g_pal[2].rgb, smoothstep(0., 1., t));
    c = mix(c, g_pal[3].rgb, smoothstep(1., 2., t));
    return mix(c, g_pal[4].rgb, smoothstep(2.2, 3., t));
}
vec3 palCycle(float t) { return pal(abs(fract(t) * 2. - 1.) * .78); }

// World-space view ray for a full-screen pass, from the scene camera.
void cameraRay(vec2 uv, out vec3 ro, out vec3 rd) {
    vec4 n = g_inv_viewproj * vec4(uv * 2. - 1., -1., 1.);
    vec4 f = g_inv_viewproj * vec4(uv * 2. - 1.,  1., 1.);
    ro = g_cam_pos.xyz;
    rd = normalize(f.xyz / f.w - n.xyz / n.w);
}
// Depth-buffer value for a world position, so raymarched pixels get DoF/fog and mix with meshes.
float worldDepth(vec3 p) {
    vec4 c = g_viewproj * vec4(p, 1.);
    return clamp(c.z / c.w * .5 + .5, 0., 1.);
}
