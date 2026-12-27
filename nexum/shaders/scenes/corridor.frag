#include "scenes/corridor_common.glsl"
#include "common/pbr.glsl"
in vec3 v_p, v_n, v_l; in vec2 v_id; in float v_seg; out vec4 o;
const float C8 = .92387953, S8 = .38268343;
// What a ray sees inside the ideal octagon: light lines, frames, haze. Wet reflections without any extra pass.
vec3 traceTunnel(vec3 p, vec3 rd, float blur) {
    float t = rd.y < 0. ? (DECK - p.y) / rd.y : 1e5;
    for (int i = 0; i < 8; i++) {
        float a = float(i) * PI / 4.; vec2 n = vec2(cos(a), sin(a));
        float k = dot(rd.xy, n);
        if (k > 1e-4) t = min(t, (AP - .3 - dot(p.xy, n)) / k);
    }
    t = clamp(t, 0., 400.);
    vec3 h = p + rd * t; float d = -h.z;
    vec2 q = abs(h.xy); float w = .16 + blur * (.25 + t * .10);
    float a1 = length(q - vec2(C8, S8) * 6.2), a2 = length(q - vec2(S8, C8) * 6.2);
    vec3 c = (stripGlow(d, .1) * exp(-a1 * a1 / (w * w)) + stripGlow(d, .4) * exp(-a2 * a2 / (w * w))) * min(1., .5 / w) * 1.6;
    float f = (fract((u_dist + d) / SEG + .5) - .5) * SEG, wf = .22 + blur * (.4 + t * .06);
    c += frameGlow(d) * exp(-f * f / (wf * wf)) * min(1., .4 / wf) * 1.4;
    c += pulseLight(d) * .35 + palCycle(.2 + (u_dist + d) / 190.) * .035;
    float fog = 1. - exp(-t * .02);
    return mix(c, hazeColor() * .4, fog);
}
void main() {
    int mat = int(floor(v_id.x)); float ao = (fract(v_id.x) - .02) / .96, rnd = fract(v_id.y);
    vec3 N = normalize(v_n), P = v_p, toV = vec3(g_cam_pos.xy, 0.) - P, V = normalize(toV);
    float d = -P.z, s = u_dist + d, dist = length(toV);
    if (dot(N, V) < 0.) N = -N;
    vec3 wp = vec3(v_l.xy, mod(s, 64.));
    float grime = fbm(wp * .9 + v_seg * 3.7, 2);

    vec3 alb = vec3(.22) + .30 * (rnd - .5) * rnd, glow = vec3(0.); float metal = .75, rough = .46 + .3 * grime;
    if (mat == 1) { alb = vec3(.45, .47, .5); rough = .28 + .2 * grime; metal = 1.; }
    if (mat == 2) { alb = mix(g_pal[2].rgb, vec3(.5), .35) * .8; rough = .33 + .15 * grime; metal = .9; }
    // Panel engraving in wall coordinates
    vec2 w = vec2(abs(N.z) > .7 ? v_l.x + v_l.y * .7 : s, dot(v_l.xy, vec2(-N.y, N.x)) + N.z * v_l.y);
    if (mat < 3 && rnd > 0.) {
        // Irregular plates: columns split into a random number of rows
        vec2 g = w * vec2(1.1, .7) + rnd * 9., fw = fwidth(g); float col = floor(g.x), n = 1. + floor(hash11(col + rnd * 77.) * 4.);
        g.y = g.y * n + hash11(col * 1.7) * 5.;
        vec2 e = .5 - abs(fract(g) - .5); e.y /= n;
        float line = 1. - smoothstep(.0, .012 + max(fw.x, fw.y), min(e.x, e.y));
        alb *= 1. - .6 * line * exp(-max(fw.x, fw.y) * 6.);
        alb *= .82 + .36 * hash12(floor(g) + rnd * 31.);
        rough -= .3 * u_wet * smoothstep(-.1, .25, noise(wp * vec3(.8, .25, .8) + 7.));   // wet streaks
    }
    if (mat == 6) {
        float tile = 1. - smoothstep(.0, .02 + fwidth(s) * .5, min(abs(fract(s / 2.) - .5) * -1. + .5, .5 - abs(fract(v_l.x / 1.7) - .5)));
        float puddle = smoothstep(-.12, .12, fbm(vec3(v_l.x * .35, 0., s * .16), 3) + (u_wet - .5) * .7);
        vec2 r = vec2(noise(vec3(v_l.x * 2.2, s * 1.3, time * .5)), noise(vec3(v_l.x * 2.2 + 40., s * 1.3, time * .5)));
        N = normalize(N + vec3(r.x, 0., r.y) * mix(.05, .012, puddle));
        alb = vec3(.05) * (1. - .6 * tile); metal = .2; rough = mix(.42, .05, puddle) + .3 * tile;
        ao = smoothstep(4.7, 3.0, abs(v_l.x)) * .7 + .3;
    }
    rough = clamp(rough, .04, .9);

    // Reflection of the tunnel itself
    vec3 R = reflect(-V, N), F0 = mix(vec3(.05), alb, metal);
    vec3 F = F0 + (max(vec3(1. - rough), F0) - F0) * pow(1. - max(dot(N, V), 0.), 5.);
    vec3 c = traceTunnel(P + N * .05, R, rough) * F * ao * (mat == 6 ? 1.6 : 1.1);
    c += (hazeColor() * .10 + palCycle(.2 + s / 190.) * .06) * alb * ao;

    // Corner light lines as line lights, nearest frame as a ring light
    vec2 q = P.xy; vec3 df = vec3(0.);
    for (int i = 0; i < 4; i++) {
        vec2 L = (i < 2 ? vec2(C8, S8) : vec2(S8, C8)) * vec2(i % 2 == 0 ? 1. : -1., 1.) * 6.1 - q;
        float r2 = dot(L, L) + .05;
        df += stripGlow(d, i < 2 ? .1 : .4) * max(dot(N.xy, L) / sqrt(r2), 0.) / (r2 + .5) * 2.8;
    }
    float f = (fract(s / SEG + .5) - .5) * SEG;
    vec3 Lr = normalize(vec3(-normalize(P.xy + 1e-3) * 1.4, f));
    df += frameGlow(d + (abs(f) < 3.9 ? -f : 0.)) * (.10 + max(dot(N, Lr), 0.)) / (1.2 + f * f * .5) * 2.6;
    c += df * alb * ao * (1. - .5 * metal) + pulseLight(d) * F * ao * .5;

    if (mat == 3) glow = stripGlow(d, rnd) * 3.2;
    if (mat == 4) glow = frameGlow(d) * 3.;
    if (mat == 5) glow = mix(palCycle(rnd * .3 + v_seg * .13), g_pal[4].rgb, .3) * (.7 + 1.6 * spec(rnd) + 2. * pulseAt(d).x) * (rnd < .08 ? .1 : 1.);
    if (mat == 7) {
        // Bays glow with the last seconds of the spectrum, drawn as bars
        float x = s * 2.5, h = hist(.03 + .92 * abs(fract(floor(x) * .031) * 2. - 1.), .02), y = sat(w.y / 5. + .5);
        float bar = smoothstep(.5, .38, abs(fract(x) - .5)) * smoothstep(.02, 0., abs(y - .5) - .05 - .42 * h);
        glow = palCycle(v_seg * .17 + y * .3) * (.8 + .8 * bass + 5. * bar * (.4 + h)) + pulseLight(d) * .7;
    }
    c += glow;

    // Haze, and the pulses scattering in it as they come through
    float fog = 1. - exp(-pow(dist * .0095 * (.45 + 1.1 * u_haze), 1.4));
    vec3 far = farLight(smoothstep(60., 230., dist));
    c = mix(c, far, fog);
    for (int i = 0; i < 4; i++) {
        float dk = (float(i) + 1. - fract(u_beat)) * SPACING;
        if (dk > d) break;
        vec2 qk = mix(g_cam_pos.xy, P.xy, dk / d);
        float rk = min(length(qk) / 6., 1.1);
        vec3 pc = pulseColor(floor(dk / SPACING + u_beat + .5));
        c += pc * (rk * rk * rk * .5 + .06) * u_pulse * u_level * u_haze * exp(-dk * .012) * smoothstep(0., 12., dk);
    }
    o = vec4(c, 1.);
}
