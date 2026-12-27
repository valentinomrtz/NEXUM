#include "scenes/monoliths_common.glsl"
#include "common/pbr.glsl"
#include "scenes/monoliths_light.glsl"
in vec3 v_pos, v_n, v_l; flat in vec4 v_look; flat in vec2 v_cell; flat in float v_top; out vec4 o;
uniform vec3 u_light;
uniform sampler2DShadow u_shadow; uniform mat4 u_shadow_mat;
// Key shadow: 6 rotated taps are enough at this softness
float keyShadow(vec3 p) {
    vec3 q = (u_shadow_mat * vec4(p, 1.)).xyz * .5 + .5;
    float a0 = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))) * TAU, s = 0.;
    for (int i = 0; i < 6; i++) {
        float a = a0 + float(i) * 2.399963, d = sqrt((float(i) + .5) / 6.) * 3.2 / 2048.;
        s += texture(u_shadow, vec3(q.xy + d * vec2(cos(a), sin(a)), q.z - .0012));
    }
    return s / 6.;
}
float topAt(vec2 xz) { return textureLod(u_state, fieldUV(xz), 0.).x; }
// Soft visibility along a ray over the height field
float fieldShadow(vec3 p, vec3 L, float maxT, float k, int n) {
    float v = 1., j = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))));
    for (int i = 0; i < n; i++) {
        float t = maxT * pow((float(i) + .4 + j * .8) / float(n), 1.5) + PITCH * .5;
        vec3 q = p + L * t;
        v = min(v, 1. + (q.y + .06 - topAt(q.xz)) * k / t);
    }
    return smoothstep(0., 1., v);
}
// Glossy reflections of the neighbouring blocks
vec3 fieldReflect(vec3 p, vec3 R, float rough, out float hit) {
    hit = 0.; vec3 c = vec3(0.); float t = PITCH * .7;
    for (int i = 0; i < 8; i++) {
        vec3 q = p + R * t; vec2 uv = fieldUV(q.xz);
        float gap = topAt(q.xz) - q.y;
        if (gap > 0.) {
            vec4 l = textureLod(u_look, uv, 0.), s = textureLod(u_soft, uv, 0.);
            hit = smoothstep(0., .12, gap) * exp(-t * .12);
            c = glowColor(l.w) * l.z * 1.6 * exp(-gap * 2.) + s.rgb * .7 + horizonColor(R) * .25;
            break;
        }
        t += PITCH * .6 + t * .2;
    }
    return c;
}
void main() {
    vec3 N = normalize(v_n), V = normalize(g_cam_pos.xyz - v_pos), P = v_pos;
    float rnd = hash12(v_cell), side = 1. - smoothstep(.35, .7, N.y), depth = max(v_top - P.y, 0.);
    float glow = v_look.z; vec3 gc = glowColor(v_look.w);
    vec4 soft = textureLod(u_soft, fieldUV(P.xz), 0.);

    float fog = max(smoothstep(8., 13.4, length(P.xz)), 1. - exp(-pow(length(g_cam_pos.xyz - P) * .035, 3.)));
    vec3 air = horizonColor(-V);
    if (fog > .985) { o = vec4(air, 1.); return; }

    // Satin ceramic; one block in nine is polished metal in a palette colour
    bool metalBlock = hash12(v_cell + 51.) > .89;
    vec3 alb = mix(vec3(.20), g_pal[1].rgb * .5, .35) * (.6 + .8 * rnd); float metal = 0., rough = .20 + .22 * rnd;
    if (metalBlock) { alb = mix(pal(rnd), vec3(.8), .25); metal = 1.; rough = .18; }

    float ao = exp(-max(soft.a - P.y, 0.) * (1.1 + 1.3 * side)) * exp(-depth * 1.4 * side);
    ao = mix(ao, 1., .06);
    vec3 R = reflect(-V, N); float fr = mix(.04, 1., pow(1. - max(dot(N, V), 0.), 5.)), hit = 0.; vec3 refl = vec3(0.);
    if (metalBlock || fr > .06) refl = fieldReflect(P + N * .03, R, rough, hit);
    vec3 c = envLight(N, V, alb, metal, rough, ao * (1. - .8 * hit));
    vec3 F = metalBlock ? alb : vec3(fr + .03);
    c += refl * hit * F;

    // Key raking across the field, a second colour from the far side, and the orb
    float sh = dot(N, u_light) > 0. ? keyShadow(P + N * .03) : 0.;
    c += directLight(N, V, u_light, mix(g_pal[2].rgb, g_pal[4].rgb, .25) * 5.5 * sh, alb, metal, max(rough, .25)) * mix(ao, 1., .5);
    vec3 L2 = normalize(vec3(-.9, .38, .35));
    c += directLight(N, V, L2, g_pal[3].rgb * 3.2 * fieldShadow(P + N * .04, L2, 2.6, 3., 3), alb, metal, max(rough, .3)) * ao;
    vec3 D = u_orb - P; float d2 = dot(D, D); vec3 Lo = D / sqrt(d2);
    float os = fieldShadow(P + N * .04, Lo, min(sqrt(d2), 4.5), 4., 5);
    c += directLight(N, V, Lo, orbColor() * 34. / (d2 + .8) * os, alb, metal, max(rough, .22));

    // Lit blocks: top panel plus a seam round the neck; their light spills into the gaps
    c += soft.rgb * (alb + .06) * (.9 + 1.4 * side) * exp(-depth * .8);
    vec2 e = abs(v_l.xz) * 2.; float panel = smoothstep(.80, .72, max(e.x, e.y)) * step(.5, N.y);
    float seam = smoothstep(.030, .018, abs(depth - .14)) * side;
    c = mix(c, gc * (.25 + 2.6 * glow), sat(glow * 3.) * max(panel * .95, seam));

    o = vec4(mix(c, air, fog), 1.);
}
