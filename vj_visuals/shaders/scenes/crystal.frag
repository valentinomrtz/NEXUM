// Glass by real ray tracing: every solid is convex, so inside it the next wall is just the nearest plane.
// Red, green and blue are traced separately with their own index of refraction (that is the "fire").
#include "scenes/crystal_light.glsl"
#include "common/noise.glsl"
uniform sampler2D u_pieces, u_solids;
centroid in vec3 v_rest, v_world;
flat in mat3 v_rot; flat in vec3 v_eye; flat in ivec3 v_id; flat in vec4 v_state;
out vec4 o;
const int P = 20, BOUNCES = 5;
vec4 planes[P]; int n_planes;
vec3 A, B, glowCol, deepCol; float glowR;       // glowing filament from A to B

void loadPlanes(sampler2D t, int row, int n) { n_planes = n; for (int i = 0; i < n; i++) planes[i] = texelFetch(t, ivec2(i, row), 0); }

vec3 jewel(vec3 wd) {                  // what a ray sees when it leaves the glass
    vec3 c = room(wd) * 1.15 + sampleEnv(wd, .06) * .85;
    for (int i = 0; i < 6; i++) {      // pin lights: the sparkle of a jeweller's window
        vec3 l = normalize(hash31(float(i) + 3.) * 2. - 1.);
        c += mix(g_pal[4].rgb, pal(float(i) / 5.), .4) * pow(max(dot(wd, l), 0.), 350.) * (9. + 26. * hat + 30. * u_flash);
    }
    return c;
}
// Light picked up along a segment that passes near the filament.
float filament(vec3 p, vec3 d, float len, out float along) {
    vec3 ba = B - A, w = p - A;
    float a = dot(ba, ba), b = dot(ba, d), e = dot(ba, w), f = dot(d, w), den = a - b * b;
    float t = clamp((b * e - a * f) / max(den, 1e-4), 0., len);
    along = sat((e + b * t) / a);
    vec3 q = w + d * t - ba * along;
    float g = dot(q, q) / (glowR * glowR);
    return exp(-g * 30.) + .10 * exp(-g * 4.);
}
// Rays leaving towards the middle of the cluster meet more glass, not the open room.
float neighbours(vec3 p, vec3 d) {
    vec3 q = p - vec3(0., .25, 0.); float t = -dot(q, d);
    return v_state.z > .5 ? 0. : smoothstep(1.25, .1, length(q + d * max(t, 0.))) * smoothstep(-.2, .5, t) * (1. - .7 * sat(v_state.x));
}
float traceChannel(vec3 p, vec3 rd, vec3 N, float ior, int ch, vec3 sigma) {
    vec3 d = refract(rd, N, 1. / ior);
    float thr = 1., col = 0.;
    for (int b = 0; b < BOUNCES; b++) {
        float t = 1e3; int hit = 0;
        for (int i = 0; i < n_planes; i++) {
            float dn = dot(planes[i].xyz, d);
            if (dn > 1e-4) { float ti = (planes[i].w - dot(planes[i].xyz, p)) / dn; if (ti < t) { t = ti; hit = i; } }
        }
        t = max(t, 0.);
        float s, g = filament(p, d, t, s), h = hist(v_state.y, s * .16);      // pulses climb from the core to the tip
        col += thr * g * glowCol[ch] * (.10 + 3.2 * h * h) * smoothstep(0., .12, s) * (1. - .5 * s);
        p += d * t; thr *= exp(-t * sigma[ch]);
        vec3 n = planes[hit].xyz, ex = refract(d, -n, ior);
        float F = 1.;
        if (dot(ex, ex) > .5) {
            float x = 1. - max(dot(ex, n), 0.); F = .045 + .955 * x * x * x * x * x;
            float nb = neighbours(p, ex);
            col += thr * (1. - F) * mix(jewel(v_rot * ex)[ch], deepCol[ch], nb * .85);
        }
        thr *= F;
        if (thr < .03) return col;
        d = reflect(d, n);
    }
    return col + thr * room(v_rot * d)[ch];
}
vec3 glassColor(vec3 p, vec3 rd, vec3 N, vec3 sigma) {
    vec3 c; float k = .012 + .085 * u_fire;
    for (int ch = 0; ch < 3; ch++) c[ch] = traceChannel(p, rd, N, 1.52 + k * float(ch), ch, sigma);
    return c;
}
void main() {
    vec4 inf = texelFetch(u_pieces, ivec2(P + 2, v_id.x), 0);
    vec4 b = texelFetch(u_solids, ivec2(P, v_id.z), 0), t = texelFetch(u_solids, ivec2(P + 1, v_id.z), 0);
    int nPiece = int(inf.x + .5), nExt = int(inf.y + .5);
    A = b.xyz; B = mix(b.xyz, t.xyz, .86); glowR = b.w;
    vec3 tone = palCycle(v_state.y * .8 + .1);
    deepCol = tone * tone * (.10 + .5 * u_flash + .25 * kick) + g_pal[0].rgb;
    glowCol = tone * (1.2 + 5. * u_glow) * (.35 + .65 * energy + .8 * kick * step(v_state.y, .4)) * u_glow * 3.2;

    vec3 rd = normalize(v_rest - v_eye), p = v_rest;
    float px = length(v_world - g_cam_pos.xyz) * 2. * g_res.w / g_proj[1][1];

    // bevel: near an edge lean the normal towards the neighbouring facet
    loadPlanes(u_pieces, v_id.x, nPiece);
    vec3 N = planes[v_id.y].xyz, Nb = N, ax = normalize(t.xyz - b.xyz);
    float side = smoothstep(.35, .1, abs(dot(N, ax))), al = dot(p - b.xyz, ax) / b.w;
    float ed = 1e3, cr = 1e3; vec3 nn = N;
    for (int i = 0; i < nPiece; i++) if (i != v_id.y) {
        float dN = dot(planes[i].xyz, N), e = (planes[i].w - dot(planes[i].xyz, p)) / sqrt(max(1. - dN * dN, 1e-3));
        if (i >= nExt) cr = min(cr, e); else if (e < ed) { ed = e; nn = planes[i].xyz; }
    }
    float w = smoothstep(.0, .05, v_state.x);               // 0: one healed crystal, 1: separate pieces
    float bw = max(.055 * sqrt(b.w), 1.5 * px);
    float bev = smoothstep(bw, 0., max(ed, 0.));
    Nb = normalize(mix(N, normalize(N + nn), bev));
    // growth striations across the prism faces, as on real quartz
    float stri = noise(vec2(al * 7., float(v_id.y) * 9.)) + .5 * noise(vec2(al * 19., float(v_id.y) * 5.)) * smoothstep(.5, .1, px * 19. / b.w);
    vec3 wob = vec3(noise(p * 2.3 + 1.), noise(p * 2.3 + 8.), noise(p * 2.3 + 15.));      // facets are never perfectly flat
    Nb = normalize(Nb + ax * stri * side * .06 + wob * .05);
    if (dot(Nb, rd) > -.02) Nb = N;

    vec3 sigma = (1. - pow(max(tone / max(max(tone.r, max(tone.g, tone.b)), .01), .02), vec3(.4))) * u_tint * 3.4 / max(b.w * 2., .2);
    vec3 c = vec3(0.), cw = vec3(0.);
    if (w > 0.) c = glassColor(p, rd, Nb, sigma);
    if (w < 1.) { loadPlanes(u_solids, v_id.z, int(t.w + .5)); cw = glassColor(p, rd, Nb, sigma); }
    c = mix(cw, c, w);

    float F = .09 + .91 * pow(1. - max(-dot(Nb, rd), .10), 5.);
    vec3 R = v_rot * reflect(rd, Nb);
    c = c * (1. - F) + sampleEnv(R, .03) * F * 1.8;
    c += sampleEnv(R, .25) * bev * .16;
    // the heart of the cluster glows through the roots of the crystals
    float root = exp(-dot(p, p) * 1.5) * (1. - v_state.z) * (1. - w);
    c += mix(tone, g_pal[4].rgb, .3) * root * u_glow * (.25 + 1.6 * bass * energy + 1.8 * kick);

    // light leaking through the fracture lines
    float lw = max(.008, .9 * px);
    float seam = exp(-max(cr, 0.) / lw) + .35 * exp(-max(cr, 0.) / (lw * 5.));
    float crackFace = step(float(nExt) - .5, float(v_id.y));
    vec3 hot = mix(tone, g_pal[4].rgb, .35);
    c += hot * seam * u_crack * u_crack * (1.5 + 5. * buildup + 3. * kick) * (1. - .6 * w);
    c += hot * crackFace * w * (.03 + .30 * u_flash);
    // slivers of hot colour along silhouettes would crawl even with MSAA: cap them
    float lim = mix(1.6, 7., smoothstep(0., 3. * px, ed) * smoothstep(.0, .25, -dot(N, rd)));
    float m = max(c.r, max(c.g, c.b));
    o = vec4(max(c, 0.) * min(1., lim / max(m, 1e-3)), 1.);
}
