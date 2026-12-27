// Temporal anti-aliasing: reproject last frame by depth, clamp it to what the pixel's neighbourhood shows now.
in vec2 v_uv; out vec4 o;
uniform sampler2D u_now, u_hist;
uniform mat4 u_prev_vp;
uniform float u_keep;
vec3 squash(vec3 c) { return c / (1. + max(c.r, max(c.g, c.b))); }      // weigh in display range so highlights don't flicker
vec3 unsquash(vec3 c) { return c / max(1. - max(c.r, max(c.g, c.b)), 1e-3); }
void main() {
    ivec2 px = ivec2(gl_FragCoord.xy), hi = textureSize(u_now, 0) - 1;
    vec4 c = texelFetch(u_now, px, 0); vec3 now = squash(c.rgb), lo = now, up = now, m = vec3(0.), m2 = vec3(0.);
    float t = c.a;
    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
        vec4 s = texelFetch(u_now, clamp(px + ivec2(i, j), ivec2(0), hi), 0);
        vec3 q = squash(s.rgb); m += q; m2 += q * q; t = min(t, s.a);
    }
    m /= 9.; vec3 sd = sqrt(max(m2 / 9. - m * m, 0.)); lo = m - 1.25 * sd; up = m + 1.25 * sd;
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    vec4 q = u_prev_vp * vec4(ro + rd * t, 1.);
    vec2 uv = q.xy / q.w * .5 + .5;
    float keep = all(greaterThan(uv, vec2(0.))) && all(lessThan(uv, vec2(1.))) && q.w > 0. ? u_keep : 0.;
    vec3 h = clamp(squash(textureLod(u_hist, uv, 0.).rgb), lo, up);
    o = vec4(unsquash(mix(now, h, keep)), 1.);
}
