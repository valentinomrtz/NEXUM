#include "scenes/ferrofluid_common.glsl"
in vec2 v_uv; out vec4 o;
uniform sampler2D u_mirrored;
void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    vec3 c = cove(rd);
    gl_FragDepth = 1.;
    float t = (FLOOR_Y - ro.y) / rd.y;
    if (rd.y < 0.) {
        vec3 p = ro + rd * t; vec2 q = p.xz - u_hero.xz; float r = length(q);
        float far = smoothstep(4., 16., r);
        // ripples pushed out by each kick, plus a slow swell
        vec2 g = vec2(noise(vec3(p.xz * .9, flow * .35)), noise(vec3(p.zx * .9, flow * .35 + 9.))) * .012;
        for (int i = 0; i < 4; i++) {
            float x = r - u_ripples[i].x;
            g += q / max(r, .2) * sin(x * 15.) * exp(-x * x * 7.) * u_ripples[i].y * .09;
        }
        vec3 N = normalize(vec3(-g.x, 1., -g.y));
        vec3 R = reflect(rd, N); R.y = abs(R.y);
        float F = .42 + .58 * pow(1. - max(dot(-rd, N), 0.), 4.);
        vec3 refl = cove(R);
        vec2 uv = v_uv + vec2(dot(g, vec2(g_view[0][0], g_view[2][0])), g.y) * vec2(1.6, 2.6);
        // glossy: the reflection softens with distance from the camera's mirror point
        vec4 m = vec4(0.); float a0 = dither(gl_FragCoord.xy) * TAU;
        for (int i = 0; i < 6; i++) { float a = a0 + float(i) * 2.4; m += textureLod(u_mirrored, uv + vec2(cos(a), sin(a) * 1.8) * sqrt(float(i) + .5) * .0022, 1.2); }
        m /= 6.;
        refl = mix(refl, m.rgb, m.a);
        float shade = 1. - .62 * exp(-r * r * .75);
        vec3 base = mix(g_pal[1].rgb, g_pal[2].rgb, .3) * .10 * shade * (.4 + 1.2 * u_backdrop);
        vec3 fl = base + refl * F * mix(shade, 1., .4);
        c = mix(fl, c, far);
    }
    o = vec4(c, 1.);
}
