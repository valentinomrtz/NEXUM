// Null geodesics around a Schwarzschild hole. For light, the path is exactly that of a particle
// with acceleration -3/2 rs h^2 p / r^5 (h = |p x v|), so a cheap leapfrog gives the true lensed picture.
#include "common/noise.glsl"
in vec2 v_uv; out vec4 o;
uniform sampler2D u_plasma;
uniform float u_rs, u_outer, u_phase, u_jet, u_nebula, u_age;   // u_rs: Schwarzschild radius
const float H = .13;
#define R_IN (2.35 * u_rs)

vec4 plasma(float ang, float x, float omega, float lod) {
    // Orbital shear would wind the texture up forever: advect two copies for a while and crossfade.
    vec4 s = vec4(0.);
    for (int i = 0; i < 2; i++) {
        float ph = u_phase * .16 + .5 * float(i), f = fract(ph), id = floor(ph) + 7. * float(i);
        float w = 1. - abs(f * 2. - 1.);
        vec2 uv = vec2((ang - omega * (f - .5) * 6.2) / TAU + id * .381, x * .92 + .04);
        s += w * textureLod(u_plasma, uv, lod);
    }
    return s;
}

// Emission (rgb) and opacity (a) of the disk where a ray crosses it.
vec4 disk(vec3 q, vec3 v, float foot, float layer) {
    float r = length(q.xz);
    float x = (r - R_IN) / (u_outer - R_IN);
    if (x < 0. || x > 1.) return vec4(0.);
    float ang = atan(q.z, q.x);
    float lod = log2(max(foot * 512. / (u_outer - R_IN), .5));
    vec4 n = plasma(ang + layer * 1.7, x, 7. / pow(r, 1.5), lod);
    float edge = smoothstep(0., .04, x) * smoothstep(1., .5, x + (n.g - .5) * .6);
    // the spectrum lives in concentric rings, lows inside, separated by thin gaps
    float ri = x * 15., rf = fract(ri), rw = min(.5, exp2(lod) * 15. / 512.);
    float ring = smoothstep(0., .16 + rw, rf) * smoothstep(1., .84 - rw, rf);
    float band = spec((floor(ri) + .5) / 15. * .92 + .03);
    float gas = sat(3.6 * (n.r - mix(.47, .37, energy))) * mix(1., smoothstep(.3, .62, n.a), .8);
    float dens = (gas * (.35 + .65 * ring) + .25 * sat(n.g * 1.6 - .5)) * edge;

    // Doppler + gravitational shift of matter on circular orbits
    float beta = min(.6, sqrt(.5 * u_rs / max(r - u_rs, .3)));
    vec3 vel = beta * normalize(vec3(-q.z, 0., q.x));
    float g = sqrt(1. - beta * beta) / (1. + dot(vel, normalize(v))) * sqrt(1. - u_rs / r) * 1.25;
    float boost = pow(g, 2.3);

    float heat = pow(1. - x, 1.6), wv = hist(.09, x * .22);
    vec3 c = pal(sat(heat * mix(.5, .74, energy) + (g - 1.) * .55 + .5 * (n.r - .5)));
    float e = .10 + (1.1 + 1.7 * energy) * heat * heat + 3.6 * band * band * ring + 1.6 * wv * wv * (1. - x) * energy;
    e += 3. * kick * exp(-x * 12.);
    float live = mix(.40, 1.3, energy);     // the disk cools down in breakdowns
    vec3 em = c * e * (dens * .35 + 1.9 * dens * dens) * boost * 1.4 * live;
    em += pal(sat(.3 + heat)) * pow(n.b, 4.) * edge * boost * (.35 + 3.5 * band * band) * live;
    float s = (x - u_age * .5) * 14.;      // shock ring after the drop
    em += mix(g_pal[4].rgb, g_pal[3].rgb, .4) * exp(-s * s) * edge * 4. * exp(-u_age * 1.) * dens;
    return vec4(em, sat(dens * 1.5));
}

// Integral of a Gaussian column around the spin axis over one straight ray segment (closed form, so no banding).
float erfa(float x) { float a = abs(x); return sign(x) * (1. - 1. / pow(1. + a * (.278393 + a * (.230389 + a * (.000972 + a * .078108))), 4.)); }
vec3 jetLight(vec3 p, vec3 d) {
    float A = dot(d.xz, d.xz) + 1e-5, B = dot(p.xz, d.xz), C = dot(p.xz, p.xz);
    float tc = clamp(-B / A, 0., 1.);
    float y = p.y + d.y * tc, h = abs(y);
    if (h > 26.) return vec3(0.);
    float n = noise(vec3(p.xz + d.xz * tc, h * .9 - flow * 5.)) + .5 * noise(vec3(p.xz * 2., h * 2.6 - flow * 9.));
    float pulse = noise(vec2(h * .55 - flow * 4., sign(y) * 7.)) + .5;
    float an = atan(p.z + d.z * tc, p.x + d.x * tc);      // twin helices wound around the beam
    float rho = length(p.xz + d.xz * tc), wh = .05 + .15 * h;
    n += 1.1 * sin(2. * an + h * 2.2 - flow * 9.) * smoothstep(0., .8, rho / wh);
    vec3 c = vec3(0.);
    for (int k = 0; k < 2; k++) {
        float w = (k == 0 ? .045 + .02 * h : wh * (1. + .2 * n));
        float sa = sqrt(A) / w;
        float I = exp(-max(C - B * B / A, 0.) / (w * w)) * w * .886 / sqrt(A) * (erfa(sa * (1. + B / A)) - erfa(sa * B / A));
        c += (k == 0 ? g_pal[4].rgb * 9. : mix(g_pal[3].rgb, g_pal[2].rgb, sat(h * .09)) * (.35 + 1.5 * sat(n))) * I * length(d);
    }
    float reach = smoothstep(26. * min(u_jet, 1.), 10. * min(u_jet, 1.), h) * smoothstep(.7, 1.8, h);
    return c * reach * (.7 + .5 * pulse) * u_jet * (1. + .7 * kick);
}

vec3 sky(vec3 d) {
    float foot = min(max(length(dFdx(d)), length(dFdy(d))), .5);
    // nebula: domain-warped ridges; octaves fade out as the lens squeezes them below a pixel
    vec3 wp = vec3(noise(d * 1.6), noise(d * 1.6 + 9.), noise(d * 1.6 + 21.));
    vec3 q = d * 2.1 + 4. + wp * 1.3;
    float a = .5, f = 0., fr = 2.1;
    for (int i = 0; i < 6; i++) {
        f += a * (1. - abs(noise(q)) * 2.6) * smoothstep(.7, .2, foot * fr);
        q = q * 2.07 + 7.3 + wp; fr *= 2.07; a *= .6;
    }
    float cloud = max(f + .9 * wp.x - .30, 0.);
    cloud = cloud * cloud * 1.1;
    vec3 c = mix(g_pal[1].rgb, g_pal[2].rgb, sat(.35 + 1.6 * wp.y));
    c = mix(c, g_pal[3].rgb, smoothstep(.5, 1.6, cloud) * .7);
    c = c * (cloud * (.55 + .5 * bass) + .010) * u_nebula + g_pal[0].rgb;
    // stars, two sizes; never smaller than a pixel, dimmed instead
    for (int k = 0; k < 2; k++) {
        float sc = k == 0 ? 26. : 70.;
        vec3 s = d * sc, id = floor(s), h = hash33(id + 11. * float(k));
        float dist = length(fract(s) - (.25 + .5 * h.zxy));
        float rad = k == 0 ? .09 : .10, fp = max(foot * sc * .8, 1e-4), rr = max(rad, fp);
        float b = smoothstep(rr, 0., dist) * min(1., rad * rad / (fp * fp)) * step(k == 0 ? .82 : .9, h.x);
        float tw = .6 + .4 * sin(time * (1.5 + 4. * h.y) + h.z * 50.) + 2. * hat * step(.6, h.y);
        c += mix(g_pal[4].rgb, pal(h.z), .45) * b * tw * (k == 0 ? 14. : 7.);
    }
    return c;
}

void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    vec3 p = ro, v = rd, L = cross(p, v);
    float h2 = dot(L, L), k = -1.5 * u_rs * h2;
    float r = length(p), far = max(r, u_outer) + 3., path = 0., px = 2. * g_res.w / g_proj[1][1];
    vec3 col = vec3(0.), acc = k * p / pow(r, 5.);
    float T = 1.; bool fell = false; int hits = 0;
    // Impact parameter, conserved along the path: light is captured exactly when b < sqrt(27)/2 rs.
    float edge = 1. / sqrt(1. / h2 - u_rs / (r * r * r)) / (2.598 * u_rs) - 1., ew = max(fwidth(edge), 1e-4);
    for (int i = 0; i < 84; i++) {
        float dt = r * (r < 4. * u_rs ? .10 : .15);
        vec3 q = p + v * dt + .5 * acc * dt * dt;
        float r1 = length(q);
        vec3 a1 = k * q / (r1 * r1 * r1 * r1 * r1);
        // three sheets give the disk body and parallax; the outer two are thin veils
        if (min(abs(p.y), abs(q.y)) < H || p.y * q.y < 0.) for (int j = -1; j <= 1; j++) {
            float y = float(j) * H * sign(v.y);
            if ((p.y - y) * (q.y - y) >= 0.) continue;
            float t = (p.y - y) / (p.y - q.y);
            float foot = (path + dt * t) * px / max(abs(normalize(v).y), .18) * exp2(2.2 * float(hits / 3));
            vec4 d = disk(mix(p, q, t), v, foot, float(j)) * (j == 0 ? 1. : .3);
            col += T * d.rgb; T *= 1. - d.a; hits++;
        }
        if (u_jet > .01) col += T * jetLight(p, q - p);
        v += .5 * (acc + a1) * dt; p = q; acc = a1; r = r1; path += dt;
        if (r < 1.02 * u_rs) { fell = true; break; }
        if (T < .02 || (r > far && dot(p, v) > 0.)) break;
    }
    if (!fell && T > .02) col += T * sky(normalize(v)) * smoothstep(-ew, ew, edge);
    // photon ring: light that circled the hole at 1.5 rs before escaping
    float ring = exp(-max(edge, 0.) * 34.) * .5 + exp(-abs(edge - .006) / max(.006, .8 * ew)) * min(1., .006 / ew + .25) * 2.;
    col += T * ring * smoothstep(-2. * ew, ew, edge) * mix(g_pal[4].rgb, g_pal[3].rgb, .35) * (1.1 + 2.5 * kick);
    o = vec4(col, 1.);
}
