// Apollonian sphere-inversion lattice, cut by a pointed nave so the flight path is always free.
#include "common/pbr.glsl"
#include "common/noise.glsl"
in vec2 v_uv; out vec4 o;
uniform vec2 u_jitter;
uniform float u_base, u_size, u_veins, u_shafts, u_fog, u_rose, u_age, u_punch;
const float FLOOR = -.60, FAR = 15., STRETCH = 1.25;
const vec3 L = normalize(vec3(.60, .66, -.45));     // towards the windows
vec4 trap;                                          // closest approach to the axes / centre while folding

// > 0 outside the nave (pointed arch, two arcs)
float nave(vec3 p) { return length(vec2(abs(p.x) + 1.35, max(p.y - .12, 0.) * .8)) - 1.35 - .50; }
float lattice(vec3 p) {
    float size = u_size + .06 * sin((p.z - u_base) * .39);     // bays differ slowly from one another
    p = vec3(p.x + 1., p.y / STRETCH + .56, p.z);
    float s = 1.; trap = vec4(9.);
    for (int i = 0; i < 8; i++) {
        p = -1. + 2. * fract(.5 * p + .5);
        float r2 = dot(p, p), k = size / r2;
        trap = min(trap, vec4(abs(p), r2));
        p *= k; s *= k;
    }
    return .27 * abs(p.y) / s;
}
float map(vec3 p) { return max(lattice(p), -nave(p)); }

float march(vec3 ro, vec3 rd, float tmax, float px, int steps, out bool hit) {
    float t = .01; hit = false;
    for (int i = 0; i < steps && t < tmax; i++) {
        float h = map(ro + rd * t), e = px * t;
        if (h < e) { hit = true; break; }
        t += h * 1.15 + e * .5;
    }
    return min(t, tmax);
}
// Tall windows high on the right wall, one per bay; light and shaft use the same mask.
float windows(vec3 p) {
    vec3 q = p + L * ((1.9 - p.x) / L.x);
    float z = abs(fract(q.z * .5) - .5) * 2.;       // 0..1 across a bay
    return smoothstep(.26, .15, z) * smoothstep(1.15, 1.35, q.y) * smoothstep(2.35, 2.1, q.y);
}
// Exact length of the ray inside the light beams (each beam is a slab in q.y times a slab in q.z), so no sampling noise.
float shafts(vec3 ro, vec3 rd, float tmax) {
    vec3 q0 = ro + L * ((1.9 - ro.x) / L.x), dq = rd - L * (rd.x / L.x);
    float sy = abs(dq.y) < 1e-4 ? 1e-4 : dq.y, y1 = (1.25 - q0.y) / sy, y2 = (2.22 - q0.y) / sy;
    float a = max(min(y1, y2), 0.), b = min(max(y1, y2), tmax), s = 0.;
    float x2 = (1.9 - ro.x) / (abs(rd.x) < 1e-4 ? 1e-4 : rd.x); if (x2 > 0.) b = min(b, x2);
    float sz = abs(dq.z) < 1e-4 ? 1e-4 : dq.z, k0 = floor(q0.z * .5);
    for (int i = -3; i <= 9; i++) {
        float zc = (k0 - float(i)) * 2., z1 = (zc - .21 - q0.z) / sz, z2 = (zc + .21 - q0.z) / sz;
        float lo = max(a, min(z1, z2)), hi = min(b, max(z1, z2)), m = clamp(.5 * (lo + hi), 0., 20.);
        s += max(hi - lo, 0.) * exp(-m * .13) * smoothstep(.15, 1.6, m);
    }
    return s;
}
vec3 sunColor() { return mix(g_pal[3].rgb, g_pal[4].rgb, .3); }
vec3 fogColor(vec3 rd) {
    float a = max(dot(rd, normalize(vec3(0., .05, -1.))), 0.);
    vec3 c = mix(g_pal[0].rgb + g_pal[1].rgb * .02, g_pal[1].rgb * .16, a * a * a);
    c += mix(g_pal[1].rgb, g_pal[2].rgb, .6) * (.16 + .55 * energy + .6 * kick) * pow(a, 22.) * (.4 + u_rose);
    return c;
}
// Travelling light: veins show the spectrum as it was, so the music runs away down the nave.
float pulse(float band, float dist) { float h = hist(band, dist * .055); return h * h; }

vec3 shade(vec3 p, vec3 rd, float t, float px, bool full) {
    map(p); vec4 tr = trap;
    float e = max(px * t, .0006) * 1.4;
    vec2 k = vec2(1, -1);
    vec3 N = normalize(k.xyy * map(p + k.xyy * e) + k.yyx * map(p + k.yyx * e) + k.yxy * map(p + k.yxy * e) + k.xxx * map(p + k.xxx * e));
    if (dot(N, rd) > 0.) N = normalize(N - rd * (dot(N, rd) + .02));
    float ao = 1.;
    if (full) {
        float s = 0.;
        for (int i = 1; i <= 4; i++) { float d = .012 * float(i * i); s += max(d - map(p + N * d) * 2.6, 0.) / d; }
        ao = pow(sat(1. - s * .25), 1.4);
    }
    vec3 V = -rd;
    float gold = smoothstep(.42, .20, tr.w);
    // coffers and filigree: contour lines of the orbit trap, gilded; they fade out before they alias
    vec2 iso = tr.xz * 7., fw = clamp(fwidth(iso), .02, 9.), gl = abs(fract(iso) - .5);
    vec2 ln = smoothstep(.5 - .07 - fw, vec2(.5 - .03), gl) * exp(-fw * fw * 14.);
    float fil = max(ln.x, ln.y), cell = hash12(floor(iso) + 3.);
    gold = max(gold, fil);
    vec3 stone = mix(vec3(.30), g_pal[0].rgb + g_pal[2].rgb * .2, .45);
    vec3 metal = mix(mix(g_pal[2].rgb, g_pal[3].rgb, .6), g_pal[4].rgb, .30);
    vec3 alb = mix(stone, metal, gold);
    float rough = mix(.45, .26, gold) + min(px * t * 45., .4);        // rougher when sub-pixel: no sparkle
    vec3 c = envLight(N, V, alb, gold * .9, rough, ao) * mix(.45, .95, gold) * (.35 + .6 * energy + .15 * bass) * exp(-t * .10);
    c += directLight(N, V, L, sunColor() * 16. * windows(p) * u_shafts * (.6 + .5 * energy), alb, gold * .9, rough) * ao;
    // the rose window backlights everything that faces it
    vec3 R = normalize(vec3(-p.x, .35 - p.y, -4.));
    c += directLight(N, V, R, mix(g_pal[2].rgb, g_pal[3].rgb, .4) * (.8 + 2.4 * energy + 3. * kick) * (.4 + u_rose), alb, gold * .9, rough) * ao;
    // spectrum in the grooves between the spheres
    float vein = pow(sat(1. - tr.z * 9.), 3.) * (1. - sat(px * t * 40.) * .5);
    float band = sat(.06 + .85 * fract(abs(p.y + .6) * .42));
    float wavefront = exp(-pow((t - u_age * 9.) * .9, 2.)) * 6. * exp(-u_age * .8);
    c += pal(band) * vein * (.04 + (1.4 + 9. * energy) * pulse(band, t) + wavefront) * u_veins * 1.8 * mix(.4, 1., ao);
    // panels light up one by one, each on its own band
    float pan = pulse(cell, t) * smoothstep(.35, .9, hash12(floor(iso) + floor(g_beat.z * .5) * 1.7));
    c += pal(cell * .9) * pan * (1. - fil) * smoothstep(.6, .9, -N.y) * exp(-dot(fw, fw) * 14.) * u_veins * (.1 + 6. * energy * energy) * ao;
    return c;
}
vec3 applyFog(vec3 c, vec3 rd, float t) { float d = t * (.03 + .18 * u_fog); return mix(fogColor(rd), c, exp(-d * d * .9 - d * .22)); }

void main() {
    vec3 ro, rd; cameraRay(v_uv + u_jitter * g_res.zw, ro, rd);
    float px = 1.1 * g_res.w / g_proj[1][1];
    float tf = rd.y < 0. ? (FLOOR - ro.y) / rd.y : 1e3;
    bool hit;
    float t = march(ro, rd, min(tf, FAR), px, 90, hit);
    vec3 c;
    if (hit) c = applyFog(shade(ro + rd * t, rd, t, px, true), rd, t);
    else if (tf < FAR) {
        // polished floor: one real reflection, softly rippled by the kick
        vec3 p = ro + rd * tf;
        vec2 w = vec2(noise(vec3(p.xz * 7., flow * .6)), noise(vec3(p.xz * 7. + 9., flow * .6))) * (.012 + .05 * u_punch) / (1. + tf);
        vec3 N = normalize(vec3(w.x, 1., w.y)), r = reflect(rd, N);
        bool h2; float t2 = march(p, r, FAR - tf, px * 2.5, 44, h2);
        vec3 m = h2 ? shade(p + r * t2, r, tf + t2, px * 2., false) : fogColor(r);
        m = applyFog(m, r, t2);
        float F = .16 + .84 * pow(1. - max(dot(N, -rd), 0.), 4.);
        // inlaid runway: equaliser bars that travel away
        float x = abs(p.x), aa = px * tf / max(-rd.y, .05);
        float zc = (p.z - u_base) * 4., bar = smoothstep(.5, .5 - 4. * aa - .08, abs(fract(zc) - .5) + .12);
        float edge = smoothstep(.022 + aa, .022 - aa * .2, abs(x - .36));
        vec3 alb = mix(g_pal[0].rgb, g_pal[1].rgb, .10) * (.7 + .3 * fract(floor(zc) * .5) * 2.);
        c = alb * (.25 + 5. * windows(p) * u_shafts) + m * F;
        c += pal(.25 + .5 * x) * edge * bar * (.3 + 5. * pulse(.10, tf)) * u_veins;
        c = applyFog(c, rd, tf); t = tf;
    } else { c = fogColor(rd); t = FAR; }

    // rose window far ahead, always the vanishing point
    float tr = FAR - .5;
    if (rd.z < 0.) {
        vec3 d = rd / -rd.z; vec2 q = vec2(d.x, d.y - .055) * 4.2;
        float r = length(q), a = atan(q.y, q.x) + flow * .08, aa = 4.2 * px * 1.5;
        float open = hit || tf < FAR ? smoothstep(FAR * .55, FAR * .95, t) : 1.;
        float ring = floor(r * 6.), rf = abs(fract(r * 6.) - .5), n = 6. + 6. * ring;
        float petal = abs(fract(a / TAU * n + .5 * mod(ring, 2.)) - .5);
        float lead = smoothstep(.46, .46 - aa * 6. - .05, rf) * smoothstep(.45, .45 - aa * n / max(r, .1) / TAU - .05, petal);
        vec3 g = pal(fract(ring * .23 + .1)) * lead * (.5 + 5. * spec(ring / 6. + .05)) * smoothstep(1.02, .98, r);
        c += open * u_rose * g * 1.8;
        // beams fanning from it
        float beam = pow(sat(.5 + .8 * noise(vec3(cos(a) * 2.6, sin(a) * 2.6, flow * .2))), 2.);
        c += mix(g_pal[2].rgb, g_pal[3].rgb, .5) * beam * exp(-r * .55) * u_rose * (.18 + .5 * kick + .5 * exp(-u_age)) * smoothstep(.4, 1.4, r) * sat(t * .3);
    }
    c += sunColor() * shafts(ro, rd, t) * u_shafts * (.05 + .22 * energy + .25 * snare);
    if (any(isnan(c)) || any(isinf(c))) c = vec3(0.);      // never let a bad pixel into the history
    o = vec4(max(c, 0.), t);          // alpha = distance, for the temporal resolve
}
