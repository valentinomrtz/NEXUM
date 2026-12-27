#include "scenes/bunker_common.glsl"
in vec3 v_pos, v_n, v_obj; in vec2 v_uv; in vec4 v_i; out vec4 o;
uniform float u_flip, u_metal;

// Board-formed concrete: planks, panel joints, tie holes, water stains. Returns (tone, height).
vec2 concrete(vec2 p, vec3 w) {
    float plank = floor(p.y * 2.2), grain = smoke(vec3(p.x * .12, p.y * 1.7, plank * .37));
    float big = smoke(w * .045), fine = smoke(w * .9), streak = smoke(vec3(p.x * .9, p.y * .035, 3.));
    float tone = .62 + .5 * (big - .5) + .35 * (grain - .5) + .3 * (fine - .5) + .12 * (hash11(plank + 7.) - .5);
    tone *= mix(.62, 1.05, smoothstep(.35, .62, streak));
    float h = .5 * fine + .6 * grain;
    float gy = abs(fract(p.y * 2.2) - .5) * 2.;
    float line = smoothstep(.93, .985, gy); tone *= 1. - .35 * line; h -= line * .5;
    vec2 panel = abs(fract(p / vec2(2.5, 2.727) + .5) - .5) * vec2(2.5, 2.727);
    float joint = smoothstep(.045, .015, min(panel.x, panel.y)); tone *= 1. - .6 * joint; h -= joint;
    vec2 hc = abs(fract(p / vec2(2.5, 2.727)) - .5) * vec2(2.5, 2.727) - vec2(.75, .8);
    float hole = smoothstep(.10, .08, length(hc)); tone *= 1. - .8 * hole; h -= 2. * hole;
    return vec2(tone, h);
}
void main() {
    if (u_flip < 0. && v_pos.y < FLOOR) discard;
    vec3 N = normalize(v_n), cam = g_cam_pos.xyz;
    if (u_flip < 0.) cam.y = 2. * FLOOR - cam.y;      // light the mirrored world as seen from the mirrored eye
    vec3 V = normalize(cam - v_pos);
    if (dot(N, V) < 0.) N = -N;
    vec3 alb; float rough, metal = u_metal, ao = 1.;
    if (u_metal < .5) {
        vec3 an = abs(v_n);
        vec2 q = an.z > .5 ? v_obj.xy : (an.x > .5 ? v_obj.zy : v_obj.zx);
        vec2 c = concrete(q + v_i.x * 3.1, v_pos);
        alb = mix(vec3(.30), vec3(.30) + g_pal[1].rgb * .12, .5) * c.x;
        rough = .82 - .25 * smoothstep(.55, .3, c.x);
        vec3 dx = dFdx(v_pos), dy = dFdy(v_pos);        // bump from the height's screen derivatives
        vec3 r1 = cross(dy, N), r2 = cross(N, dx); float det = dot(dx, r1);
        vec3 grad = sign(det) * (dFdx(c.y) * r1 + dFdy(c.y) * r2);
        N = normalize(abs(det) * N - grad * .035 * exp(-length(fwidth(v_pos)) * 25.));
        ao = mix(.35, 1., smoothstep(0., 1.6, v_pos.y - FLOOR)) * mix(1., .45, smoothstep(5., 12., max(abs(v_pos.x), abs(v_pos.y))));
    } else {
        float b = smoke(v_obj * vec3(3., .3, .3) + v_i.x);
        alb = mix(vec3(.16), g_pal[1].rgb * .25 + .08, .3); rough = .28 + .25 * b;
    }
    vec3 c = envLight(N, V, alb, metal, rough, ao) * (u_metal < .5 ? .25 : .6);
    vec3 R = reflect(-V, N);
    // The LED squares as area lights: nearest point on each of four edges, for the closest rings.
    float kc = clamp(round((1. - v_pos.z) / 2.), 0., 27.);
    for (float j = -2.; j <= 2.; j++) {
        float k = kc + j; if (k < 0. || k > 27.) continue;
        vec4 g = u_ring[int(k)];
        if (g.w < .02) continue;
        vec3 col = ledColor(k) * g.w * 7.;
        float s = 4.48 * g.z, rz = 1. - 2. * k;
        vec2 lp = vec2(g.x * v_pos.x + g.y * v_pos.y, -g.y * v_pos.x + g.x * v_pos.y);
        for (int e = 0; e < 4; e++) {
            vec2 a = e < 2 ? vec2(clamp(lp.x, -s, s), e == 0 ? s : -s) : vec2(e == 2 ? s : -s, clamp(lp.y, -s, s));
            vec3 q = vec3(g.x * a.x - g.y * a.y, g.y * a.x + g.x * a.y, rz) - v_pos;
            float d2 = dot(q, q);
            c += directLight(N, V, q / sqrt(d2 + 1e-4), col / (d2 + .35), alb, metal, max(rough, .3));
        }
    }
    // Hard light from the end of the hall.
    vec3 L = u_light - v_pos; float ld = length(L); L /= ld;
    float sh = shadowPCF(v_pos + L * .15, vec3(0.), 1.6);
    c += directLight(N, V, L, backColor() * u_back * 5. * sh, alb, metal, rough);
    if (u_metal > .5) c += directLight(N, V, normalize(vec3(-.5, .8, .6)), g_pal[4].rgb * .7 + g_pal[3].rgb * 1.2, alb, metal, .4);
    c += backColor() * u_back * .10 * alb * ao;
    float f = exp(-max(length(v_pos - cam) - 6., 0.) * .035);
    o = vec4(c * f, 1.);
}
