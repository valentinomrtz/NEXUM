// Samples the surface of one model per draw, one point per texel, uniformly by area.
// 0: position, palette coordinate    1: normal, occlusion (negative = two-sided sheet)
#include "common/noise.glsl"
#include "common/sdf.glsl"
layout(location = 0) out vec4 o_pos;
layout(location = 1) out vec4 o_nrm;
uniform int u_model;
float g_seed;
float rnd() { g_seed += 1.; vec3 q = vec3(gl_FragCoord.xy, g_seed * 1.37); return hash13(q + 17.3); }
vec2 rnd2() { return vec2(rnd(), rnd()); }
vec3 rndDir() { float z = rnd() * 2. - 1., a = rnd() * TAU; return vec3(sqrt(1. - z * z) * vec2(cos(a), sin(a)), z); }
mat3 frameOf(vec3 t) { vec3 a = abs(t.y) < .9 ? vec3(0, 1, 0) : vec3(1, 0, 0), b = normalize(cross(a, t)); return mat3(b, cross(t, b), t); }
float ell(vec3 p, vec3 r) { float a = length(p / r), b = length(p / (r * r)); return a * (a - 1.) / max(b, 1e-4); }

// --- implicit models ---------------------------------------------------------------------------
float g_tint;
float sdSkull(vec3 p) {
    vec3 q = vec3(abs(p.x), p.yz);
    float d = ell(q - vec3(0, .27, -.16), vec3(.565, .53, .70));
    d = smin(d, ell(q - vec3(0, .06, .20), vec3(.45, .42, .40)), .14);
    d = smin(d, ell(q - vec3(0, -.36, .30), vec3(.27, .27, .27)), .12);                       // maxilla
    d = smin(d, sdCapsule(q, vec3(.06, .13, .60), vec3(.40, .15, .42), .060), .07);           // brow
    d = smin(d, ell(q - vec3(.37, -.20, .40), vec3(.15, .10, .13)), .08);                     // cheekbone
    d = smin(d, sdCapsule(q, vec3(.42, .12, .40), vec3(.44, -.16, .38), .045), .05);          // outer orbit
    d = smin(d, sdCapsule(q, vec3(.44, -.19, .34), vec3(.565, -.12, -.10), .034), .05);       // zygomatic arch
    d = smax(d, -ell(q - vec3(.72, .02, .22), vec3(.20, .28, .24)), .08);                     // temple
    d = smin(d, sdCapsule(q, vec3(0, .06, .60), vec3(0, -.10, .68), .040), .05);              // nasal bone
    d = smax(d, -ell(q - vec3(.215, -.025, .62), vec3(.160, .140, .40)), .035);               // orbit
    d = smax(d, -ell(q - vec3(.048, -.235, .62), vec3(.055, .105, .24)), .025);               // nose
    d = smax(d, -ell(q - vec3(0, -.66, -.14), vec3(.34, .32, .44)), .08);                     // hollow under the skull
    d = smax(d, -ell(q - vec3(.40, -.40, .40), vec3(.13, .13, .16)), .06);                    // hollow cheeks
    float ramus = sdCapsule(q, vec3(.455, -.20, -.02), vec3(.375, -.56, .10), .05);
    float j = smin(ramus, sdCapsule(q, vec3(.375, -.57, .11), vec3(.19, -.775, .43), .078), .06);
    j = smin(j, sdCapsule(q, vec3(.19, -.775, .43), vec3(0, -.81, .51), .098), .07);
    j = smin(j, ell(q - vec3(0, -.89, .555), vec3(.13, .07, .06)), .05);
    d = min(d, j);
    // Teeth: two arcs of rounded boxes
    vec2 c = vec2(q.x, q.z - .26); float a = atan(c.x, c.y), st = .185, id = min(floor(a / st) + .5, 6.5), aa = a - id * st;
    vec3 t = vec3(sin(aa) * length(c), 0, cos(aa) * length(c) - .285 + .012 * id);
    float w = .021, up = sdRoundBox(vec3(t.x, q.y + .565 - .004 * id, t.z), vec3(w, .062, .026), .014);
    float lo = sdRoundBox(vec3(t.x, q.y + .692 - .004 * id, t.z + .012), vec3(w * .96, .056, .024), .014);
    float teeth = min(up, lo);
    g_tint = teeth < d ? .97 : sat(.38 + .30 * p.z - .35 * p.y + .30 * noise(p * 2.6));
    return min(d, teeth);
}
float sdTube(vec3 p, vec3 a, vec3 b, vec3 c, float r) { return smin(sdCapsule(p, a, b, r), sdCapsule(p, b, c, r), r * .9); }
float sdHeart(vec3 p) {
    vec3 q = p; q.xy = rot(.42) * q.xy;
    float t = sat((q.y + .95) / 1.3), w = mix(.13, .60, smoothstep(0., 1., pow(t, .8)));
    float d = (length(vec3(q.x, q.y - clamp(q.y, -.85, .15), q.z * 1.12)) - w) * .8;                      // ventricles
    d += .035 * exp(-pow((q.x + .12 + .16 * q.z) * 9., 2.)) * smoothstep(-.3, .4, q.z);                   // septal groove
    d = smin(d, ell(p - vec3(-.42, .40, .10), vec3(.30, .30, .32)), .10);                                 // right atrium
    d = smin(d, ell(p - vec3(.40, .46, -.12), vec3(.30, .24, .30)), .10);                                 // left atrium
    d = smin(d, ell(p - vec3(.44, .36, .22), vec3(.17, .12, .16)), .05);                                  // auricle
    float muscle = d, v = 9.;
    v = min(v, sdTube(p, vec3(-.06, .35, .0), vec3(-.10, .88, -.02), vec3(.10, 1.08, -.10), .135));       // aorta
    v = smin(v, sdTube(p, vec3(.10, 1.08, -.10), vec3(.34, 1.0, -.22), vec3(.40, .60, -.38), .125), .08);
    v = smin(v, sdCapsule(p, vec3(-.04, 1.08, -.05), vec3(-.12, 1.42, -.04), .058), .05);
    v = smin(v, sdCapsule(p, vec3(.11, 1.13, -.10), vec3(.10, 1.46, -.10), .052), .05);
    v = smin(v, sdCapsule(p, vec3(.26, 1.08, -.17), vec3(.33, 1.42, -.18), .052), .05);
    v = min(v, sdTube(p, vec3(.10, .30, .34), vec3(.17, .70, .24), vec3(.55, .86, .02), .125));           // pulmonary trunk
    v = smin(v, sdTube(p, vec3(.17, .72, .20), vec3(-.10, .80, -.18), vec3(-.62, .74, -.20), .095), .06);
    v = min(v, sdCapsule(p, vec3(-.45, .45, .0), vec3(-.42, 1.22, -.02), .10));                           // vena cava
    v = min(v, sdCapsule(p, vec3(-.45, .30, -.05), vec3(-.40, -.35, -.22), .09));
    v = smin(v, sdCapsule(p, vec3(.5, .52, -.2), vec3(.86, .60, -.26), .06), .04);
    v = smin(v, sdCapsule(p, vec3(.5, .40, -.2), vec3(.85, .34, -.30), .06), .04);
    // Coronary arteries: branching ridges, thinner towards the apex
    vec3 s = q * vec3(3.1, 1.9, 3.1) + .35 * vec3(noise(q * 5.), noise(q * 5. + 9.), 0.);
    float n = abs(noise(s + 4.7)), n2 = abs(noise(s * 2.1 + 11.));
    float cor = max(smoothstep(.085, .0, n), .6 * smoothstep(.09, .0, n2)) * smoothstep(.5, .1, q.y);
    d = smin(d - .026 * cor, v, .045);
    g_tint = v < muscle ? .62 + .3 * sat(p.y) : .05 + .75 * cor;
    return d;
}
float sdf(vec3 p) { return u_model == 0 ? sdSkull(p) : sdHeart(p); }
// A random line hits a surface with probability proportional to area, so its crossings are a uniform sampling.
void implicitPoint(float R) {
    vec3 hit = vec3(0); float found = 0.;
    for (int k = 0; k < 5 && found < .5; k++) {
        vec3 d = rndDir(); mat3 F = frameOf(d); float r = sqrt(rnd()) * R, a = rnd() * TAU;
        vec3 o = F * vec3(r * cos(a), r * sin(a), 0.);
        float t = -sqrt(R * R - r * r), t1 = -t, last = 1.;
        for (int i = 0; i < 90 && t < t1; i++) {
            float s = sdf(o + d * t);
            if (s * last < 0.) { found += 1.; if (rnd() < 1. / found) hit = o + d * t; }
            last = s; t += max(abs(s) * .85, .012);
        }
    }
    vec2 e = vec2(.004, 0.);
    vec3 n = vec3(0, 1, 0);
    for (int i = 0; i < 3; i++) {
        float s = sdf(hit);
        n = normalize(vec3(sdf(hit + e.xyy) - s, sdf(hit + e.yxy) - s, sdf(hit + e.yyx) - s) + 1e-6);
        hit -= n * s;
    }
    float ao = 0.;
    for (int i = 1; i < 6; i++) { float h = .06 * float(i); ao += (h - sdf(hit + n * h)) / h; }
    sdf(hit);
    o_pos = vec4(hit, g_tint); o_nrm = vec4(n, clamp(1. - ao * .2, .06, 1.));
}

// --- parametric models: a surface S(part, uv) ------------------------------------------------------
vec3 knotCurve(float t) { float a = t * TAU, k = .74 + .34 * cos(3. * a); return vec3(k * cos(2. * a), k * sin(2. * a), -.42 * sin(3. * a)); }
vec3 helix(float t, float side) { float a = t * TAU * 2.3 + side * PI * .82; return vec3(.44 * cos(a), (t - .5) * 3.7, .44 * sin(a)); }
float shellR(float th) { return 1.32 * exp(.176 * (th - TAU * 3.)); }
vec3 S(int part, vec2 uv, vec4 k) {
    float a = uv.y * TAU;
    if (u_model == 1) {            // torus knot, fluted like a twisted column
        vec3 c = knotCurve(uv.x), T = normalize(knotCurve(uv.x + 1e-3) - knotCurve(uv.x - 1e-3));
        vec3 out_ = c - vec3(normalize(c.xy) * .74, 0.), B = normalize(cross(T, out_)); mat3 F = mat3(cross(B, T), B, T);   // seamless frame
        float r = .185 * (1. + .16 * cos(5. * a + uv.x * TAU * 14.));
        return c + F * vec3(cos(a), sin(a), 0) * r;
    }
    if (u_model == 2) {            // DNA
        if (part == 0) { vec3 c = helix(uv.x, k.x), T = normalize(helix(uv.x + 1e-3, k.x) - c); return c + frameOf(T) * vec3(cos(a) * .075, sin(a) * .075, 0); }
        vec3 A = helix(k.y, 0.), B = helix(k.y, 1.), T = normalize(B - A);
        if (part == 1) return mix(A, B, k.x * .5 + uv.x * .47) + frameOf(T) * vec3(cos(a), sin(a), 0) * .034;
        float b = acos(1. - 2. * uv.x);
        return (k.x < .5 ? A : B) + vec3(sin(b) * cos(a), cos(b), sin(b) * sin(a)) * .125;
    }
    if (u_model == 3) {            // rose
        if (part == 0) {
            float th = mix(-TAU, 15. * PI, uv.y), x = uv.x, ph = PI * .5 * exp(-th / (8. * PI));
            float X = 1. - .5 * pow(1.25 * pow(1. - mod(3.6 * th, TAU) / PI, 2.) - .25, 2.);
            float y = 1.95653 * x * x * pow(1.27689 * x - 1., 2.) * sin(ph), r = X * (x * sin(ph) + y * cos(ph));
            return vec3(r * sin(th), X * (x * cos(ph) - y * sin(ph)), r * cos(th)) * 1.18;
        }
        if (part == 1) { float t = uv.x; vec3 c = vec3(.22 * sin(t * 2.6), -.05 - t * 1.75, -.10 * t); return c + vec3(cos(a), 0, sin(a)) * (.045 + .05 * smoothstep(.1, 0., t)); }
        float side = k.x < .5 ? -1. : 1., t = uv.x, w = (uv.y - .5) * 2.;                                // leaves
        float wd = .36 * pow(sin(PI * pow(t, .75)), .8) * (1. + .07 * abs(sin(t * 40.)));
        vec3 l = vec3(side * (.08 + t * 1.45), .28 * sin(t * 2.4) - .16 * abs(w) * wd * 4. + .10 * w * w, w * wd);
        l.y += .02 * sin(abs(w) * 9. - t * 34.);
        return l + vec3(.15, side > 0. ? -.95 : -1.2, -.05);
    }
    // nautilus, cut in half
    float th = part == 0 ? uv.x * TAU * 3. : k.x, R = shellR(th), r = shellR(th - TAU), C = (R + r) * .5, W = (R - r) * .5, D = R * .46;
    if (part == 0) { float v = PI + uv.y * PI; vec2 e = vec2(cos(th), sin(th)) * (C + W * cos(v)); return vec3(e, D * sin(v)); }
    if (part == 1) { float s = uv.x * 2. - 1.; th -= .30 * (1. - s * s) - .15; R = 1.; vec2 e = vec2(cos(th), sin(th)) * (C + W * s); return vec3(e, -D * sqrt(1. - s * s) * uv.y); }
    th = uv.x * TAU * 2.62; R = shellR(th); r = shellR(th - TAU);
    vec2 e = vec2(cos(th), sin(th)); float m = mix(r, R, .5), q = .035 * R;
    return vec3(e * (m + q * cos(a)), q * sin(a));
}
void surfacePoint(int part, vec4 k) {
    vec2 best = vec2(.5); float sum = 0.;
    for (int i = 0; i < 10; i++) {               // resampled by area element
        vec2 uv = rnd2(); vec2 e = vec2(1e-3, 0);
        float w = length(cross(S(part, uv + e.xy, k) - S(part, uv - e.xy, k), S(part, uv + e.yx, k) - S(part, uv - e.yx, k)));
        sum += w; if (rnd() * sum < w) best = uv;
    }
    vec2 e = vec2(1e-3, 0);
    vec3 p = S(part, best, k), n = normalize(cross(S(part, best + e.xy, k) - S(part, best - e.xy, k), S(part, best + e.yx, k) - S(part, best - e.yx, k)) + 1e-9);
    float tint = .5, ao = 1.;
    if (u_model == 1) { vec3 c = knotCurve(best.x); if (dot(n, p - c) < 0.) n = -n; tint = abs(fract(best.x * 2.) * 2. - 1.); ao = .55 + .45 * cos(5. * best.y * TAU + best.x * TAU * 14.); ao = max(ao, .15); }
    if (u_model == 2) {
        vec3 c = part == 0 ? helix(best.x, k.x) : part == 1 ? p - n : (k.x < .5 ? helix(k.y, 0.) : helix(k.y, 1.));
        if (part == 1) { vec3 A = helix(k.y, 0.), B = helix(k.y, 1.), T = normalize(B - A); c = A + T * dot(p - A, T); }
        if (dot(n, p - c) < 0.) n = -n;
        tint = part == 1 ? (k.x < .5 ? .45 : .98) : k.x < .5 ? .02 : .68;
        if (part == 1) ao = .75;
        p.xy = rot(-1.05) * p.xy; n.xy = rot(-1.05) * n.xy;   // diagonal, to use the width of the frame
    }
    if (u_model == 3) {
        if (part == 0) {
            float th = best.y; tint = .02 + .24 * best.x * best.x + .06 * (1. - th); ao = mix(.10, 1., pow(best.x, 1.5));
            if (n.y < 0.) n = -n;
        } else { tint = part == 1 ? .66 : .62 + .2 * abs(best.y - .5); ao = part == 1 ? .8 : .55 + .9 * abs(best.y - .5); if (part == 1) { n = normalize(vec3(p.x - .22 * sin(best.x * 2.6), 0., p.z + .1 * best.x)); } }
        p.y += .25;
        float s = part == 0 ? .95 : .85; mat2 M = rot(-.62);
        if (part == 0) { p.y -= .25; p *= s; p.yz = M * p.yz; n.yz = M * n.yz; p.y += .30; } else { p.y -= .1; p *= s; }
        p.y += .12;
    }
    if (u_model == 6) {
        float R = length(p.xy);
        if (part == 0) { if (n.z < 0.) n = -n; float th = best.x * TAU * 3.; tint = sat(.15 + .5 * best.x + .22 * sin(th * 14.)); ao = .3 + .7 * abs(cos(PI * best.y)); }
        else if (part == 1) { tint = .92; ao = mix(1., .4, best.y); }
        else { tint = .0; }
        p.xy = rot(.25) * p.xy; p *= 1.36; p.xy += vec2(.02, .22);
    }
    o_pos = vec4(p, tint); o_nrm = vec4(n, (u_model == 3 && part != 1) || (u_model == 6 && part < 2) ? -ao : ao);
}

void galaxyPoint() {
    float r = pow(rnd(), .62) * 1.75 + .02, pick = rnd(), tint, bright = 1.;
    float g = sqrt(-2. * log(rnd() + 1e-5)) * cos(TAU * rnd()), g2 = sqrt(-2. * log(rnd() + 1e-5)) * cos(TAU * rnd());
    vec3 p;
    if (pick < .17) { p = rndDir() * pow(rnd(), 1.7) * .40; p.y *= .62; tint = .98; }                     // bulge
    else {
        bool arm = pick < .86;
        float a = 2.9 * log(r + .16) + floor(rnd() * 2.) * PI + (arm ? g * (.10 + .05 / (r + .25)) : rnd() * TAU);
        if (arm && rnd() < .16) a += .80 * smoothstep(.4, 1., r);                                         // spurs
        p = vec3(cos(a) * r, g2 * .035 * (1.4 - .4 * r), sin(a) * r);
        tint = arm ? sat(.86 - .40 * r + .10 * g2) : .04; bright = arm ? sat(1.15 - .30 * abs(g)) : .22;
        vec2 cl = floor(p.xz * 6.); if (arm && hash12(cl) > .86) { p.xz = mix(p.xz, (cl + hash22(cl)) / 6., .8 * rnd()); tint = sat(tint + .2); }   // star clusters
    }
    vec3 n = normalize(vec3(0, 1, 0) + rndDir() * .6);
    p.yz = rot(-.72) * p.yz; n.yz = rot(-.72) * n.yz; p.xy = rot(.16) * p.xy;
    o_pos = vec4(p * vec3(1.12, 1., 1.), tint); o_nrm = vec4(n, -bright);
}

// Random descent through a recursive branching structure.
void treePoint() {
    vec3 p = vec3(0, -1.25, 0); mat3 F = mat3(1, 0, 0, 0, 0, -1, 0, 1, 0);     // F[2] = growth direction (+y)
    F = mat3(vec3(1, 0, 0), vec3(0, 0, 1), vec3(0, 1, 0));
    float len = .74, rad = .105, code = 1.; bool leaf = rnd() < .56;
    int stop = leaf ? 7 : int(min(floor(pow(rnd(), .8) * 7.), 6.));
    for (int i = 0; i < 7; i++) {
        vec3 b = hash31(code * 1.618 + 2.7) - .5;
        vec3 bend = F[0] * b.x * .30 + F[1] * b.y * .30;
        if (i == stop) {
            float t = rnd(), a = rnd() * TAU, r = rad * (1. - .34 * t) * (1. + .10 * sin(a * 5. + t * 4.));
            if (i == 0) r *= 1. + 1.3 * exp(-t * 9.) * (.7 + .3 * cos(a * 5.));
            vec3 n = F[0] * cos(a) + F[1] * sin(a);
            o_pos = vec4(p + F[2] * len * t + bend * len * sin(t * PI) * .5 + n * r, .10 + .05 * float(i)); o_nrm = vec4(n, .75); return;
        }
        p += F[2] * len;
        float kids = i == 0 ? 4. : 3., c = floor(rnd() * kids); code = code * 4. + c + 1.;
        vec3 h = hash31(code * .731 + 9.1);
        float yaw = (c + .35 * (h.x - .5)) / kids * TAU + float(i) * 1.1, pit = .36 + .42 * h.y;
        vec3 d = normalize(F[2] * cos(pit) + (F[0] * cos(yaw) + F[1] * sin(yaw)) * sin(pit) + vec3(0., .05, 0.));
        F = frameOf(d); len *= .70 + .14 * h.z; rad *= .60;
    }
    vec3 d = rndDir(), n = normalize(d + F[2] * .4 + vec3(0, .5, 0));
    p += d * pow(rnd(), .4) * .105;
    o_pos = vec4(p, .22 + .48 * hash11(floor(code * .1)) + .12 * d.y); o_nrm = vec4(n, -sat(.45 + .35 * length(p.xz) + .25 * p.y));
}

void main() {
    g_seed = float(u_model) * 31.;
    float r = rnd(); vec4 k = vec4(rnd() < .5 ? 0. : 1., 0, 0, 0);
    if (u_model == 0) implicitPoint(1.15);
    else if (u_model == 4) implicitPoint(1.62);
    else if (u_model == 5) galaxyPoint();
    else if (u_model == 7) treePoint();
    else if (u_model == 1) surfacePoint(0, k);
    else if (u_model == 2) { k.y = (floor(rnd() * 30.) + .5) / 30.; surfacePoint(r < .42 ? 0 : r < .74 ? 1 : 2, k); }
    else if (u_model == 3) surfacePoint(r < .78 ? 0 : r < .84 ? 1 : 2, k);
    else { float c = floor(rnd() * 34.); k.x = c < 0. ? 0. : mix(TAU * .55, TAU * 2.62, (c + .5) / 34.); surfacePoint(r < .60 ? 0 : r < .95 ? 1 : 2, k); }
    if (u_model == 0) o_pos.xyz = o_pos.xyz * 1.42 + vec3(0, .20, 0);
    if (u_model == 4) o_pos.xyz = o_pos.xyz * 1.12 + vec3(0, -.28, 0);
    if (u_model == 1) { o_pos.xyz = vec3(o_pos.y, -o_pos.x, o_pos.z) * 1.22; o_nrm.xyz = vec3(o_nrm.y, -o_nrm.x, o_nrm.z); }
    if (u_model == 7) o_pos.xyz = o_pos.xyz * 1.05 + vec3(0, -.05, 0);
}
