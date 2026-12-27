#include "common/pbr.glsl"
#include "common/noise.glsl"
#define N_BLOBS 16
// Large areas follow a kick with a ~50 ms attack: a pulse, not a strobe.
uniform float u_hit;
#undef kick
#define kick u_hit
in vec2 v_uv; out vec4 o;
uniform vec4 u_blobs[N_BLOBS];   // centre, radius
uniform vec4 u_bound;            // sphere enclosing everything
uniform vec4 u_shock;            // origin, front radius
uniform float u_shock_amp, u_melt, u_ripple, u_iris, u_backdrop, u_tilt;

// Exponential smooth union: order independent, C-infinity, and its gradient is
// just the weighted mean of the sphere normals. Returns (unnormalised normal, distance).
vec4 blobs(vec3 p) {
    float S = 0.; vec3 G = vec3(0.);
    for (int i = 0; i < N_BLOBS; i++) {
        vec3 q = p - u_blobs[i].xyz; float l = length(q), w = exp((u_blobs[i].w - l) / u_melt);
        S += w; G += q * (w / max(l, 1e-4));
    }
    return vec4(G / S, -u_melt * log(S + 1e-30));
}
// Travelling capillary waves + the ring launched by each kick: gradient, height
vec4 ripples(vec3 p) {
    vec4 r = vec4(0.);
    const vec3 K[4] = vec3[4](vec3(5.1, 7.3, 2.2), vec3(-6.4, 3.1, 5.7), vec3(3.9, -8.2, 4.4), vec3(-9.5, -4.6, 6.8));
    for (int i = 0; i < 4; i++) {
        vec3 k = K[i]; float ph = dot(p, k) + flow * (2.1 + .7 * float(i)) + 1.6 * sin(p.y * 2.1 + p.x * 1.3 + float(i));
        r += vec4(k * cos(ph), sin(ph)) * u_ripple * .010;
    }
    vec3 q = p - u_shock.xyz; float l = length(q), x = l - u_shock.w, e = u_shock_amp * exp(-x * x * 22.);
    r += vec4(q / max(l, .05) * cos(x * 26.) * 26., sin(x * 26.)) * e;
    return r;
}
float map(vec3 p) { return blobs(p).w - ripples(p).w; }

float panel(vec3 r, vec3 c, vec3 up, vec2 size, float soft) {
    c = normalize(c); vec3 x = normalize(cross(up, c)), y = cross(c, x);
    float z = dot(r, c); if (z <= 0.) return 0.;
    vec2 p = abs(vec2(dot(r, x), dot(r, y)) / z) - size;
    return smoothstep(soft, -soft, max(p.x, p.y));
}
vec3 backdrop(vec3 rd) {
    vec3 f = -vec3(g_view[0][2], g_view[1][2], g_view[2][2]), s = vec3(g_view[0][0], g_view[1][0], g_view[2][0]);
    vec3 u = cross(s, f);
    vec2 q = vec2(dot(rd, s), dot(rd, u));
    q += .16 * vec2(noise(vec3(q * 2.1, flow * .09)), noise(vec3(q * 2.1, flow * .09 + 7.)));
    float a = q.x * .8 + q.y * .9;
    vec3 c = mix(g_pal[1].rgb * .52, g_pal[3].rgb * .55, smoothstep(-.42, .42, a));
    c = mix(c, c * c * .8 + g_pal[0].rgb, .8 * smoothstep(.15, .85, length(q - vec2(.05, .0)) + .3 * abs(q.x)));
    vec2 h = q - vec2(.16, .14);
    c = mix(c, mix(g_pal[2].rgb, g_pal[3].rgb, .15) * (.95 + .5 * kick), exp(-dot(h, h) * 13.) * .8);
    return c * (.3 + 1.2 * u_backdrop);
}
// The room the metal mirrors. High contrast is what makes chrome read as chrome.
vec3 room(vec3 d) {
    float w = noise(d * 1.15 + vec3(0., flow * .10, 0.));
    float y = d.y + .45 * w + u_tilt * d.x, az = atan(d.x, d.z);
    // silver sky over a black floor, with a coloured glow where they meet
    vec3 silver = mix(vec3(luma(g_pal[4].rgb)), g_pal[4].rgb, .6), side = mix(g_pal[1].rgb, g_pal[3].rgb, .5 + .5 * sin(az + flow * .1));
    float sky = smoothstep(.0, .05, y);
    float v = .5 + .5 * sin(y * 7.5 + 2.2 * noise(d * 1.6 + 4. + flow * .06));
    float sheen = v * (.62 + .38 * sin(y * 15. + az * 2. + 3. * noise(d * 2.3 - flow * .05)));
    vec3 c = mix(g_pal[0].rgb * .5 + side * .025, silver * (.25 + .85 * sheen), sky * smoothstep(.12, .75, v));
    c += side * 1.5 * exp(-abs(y - .03) * 7.) * mix(1., .55, sky);
    c += mix(g_pal[2].rgb, side, .35) * smoothstep(-.12, -.8, y) * (.12 + .75 * smoothstep(.2, .9, v)) * (.8 + .7 * kick);
    c += silver * 6. * panel(d, vec3(-.2, 1., .5), vec3(0, 0, 1), vec2(.62, .2), .10);
    c += silver * 4. * panel(d, vec3(-1., .35, .6), vec3(.1, 1, 0), vec2(.09, .8), .03);
    c += mix(silver, g_pal[2].rgb, .5) * 3. * (1. + 1.5 * snare) * panel(d, vec3(1., .1, .35), vec3(-.15, 1, 0), vec2(.05, .9), .02);
    return c;
}
vec3 metalTint(float nv, vec3 p) {
    float ph = 1.15 * (1. - nv) + .35 * noise(p * 1.1 + flow * .08) + flow * .015;
    vec3 film = palCycle(ph); film /= max(max(film.r, max(film.g, film.b)), .12);
    return mix(vec3(.93), film, u_iris * smoothstep(.95, .25, nv));
}
bool hitBound(vec3 ro, vec3 rd, out float a, out float b) {
    vec3 q = ro - u_bound.xyz; float h = dot(q, rd), d = h * h - dot(q, q) + u_bound.w * u_bound.w;
    if (d < 0.) return false;
    d = sqrt(d); a = max(-h - d, 0.); b = -h + d; return b > 0.;
}
vec3 normalAt(vec3 p) { vec4 g = blobs(p); vec3 n = normalize(g.xyz); vec3 r = ripples(p).xyz; return normalize(n - (r - n * dot(r, n))); }

vec3 shade(vec3 p, vec3 rd) {
    vec3 N = normalAt(p), V = -rd;
    float nv = sat(dot(N, V));
    if (nv < .02) { N = normalize(N + V * (.02 - dot(N, V))); nv = .02; }
    vec3 R = reflect(rd, N), tint = metalTint(nv, p);
    // one true bounce: blobs mirror each other
    float t = .05, d = 1.; bool hit = false;
    for (int i = 0; i < 26; i++) {
        d = map(p + R * t);
        if (d < .004) { hit = true; break; }
        t += d; if (t > 4.) break;
    }
    vec3 c;
    if (hit) {
        vec3 p2 = p + R * t, N2 = normalAt(p2), R2 = reflect(R, N2);
        c = room(R2) * metalTint(sat(-dot(R, N2)), p2) * .8 * smoothstep(.05, .45, t);
    } else c = room(R) * smoothstep(-.02, .10, d / t + .02 * t);
    float F = .86 + .14 * pow(1. - nv, 5.);
    c = c * tint * F;
    vec3 rim = mix(g_pal[2].rgb, g_pal[3].rgb, smoothstep(-.4, .4, N.x));
    return c + rim * pow(1. - nv, 4.) * (.5 + .8 * kick);
}
void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    vec3 c = backdrop(rd);
    float a, b;
    if (hitBound(ro, rd, a, b)) {
        float t = a, d = 1., px = 2. / (g_proj[1][1] * resolution.y), near = 1e3, tn = a; bool hit = false;
        for (int i = 0; i < 72; i++) {
            d = map(ro + rd * t);
            float k = d / (px * t);
            if (k < near) { near = k; tn = t; }
            if (k < .35) { hit = true; break; }
            t += d * .92; if (t > b) break;
        }
        // rays that graze within a pixel are blended: cheap silhouette antialiasing
        float cov = hit ? 1. : 1. - smoothstep(.35, 1.5, near);
        if (cov > 0.) c = mix(c, shade(ro + rd * (hit ? t : tn), rd), cov);
    }
    o = vec4(c, 1.);
}
