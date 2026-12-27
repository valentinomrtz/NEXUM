// Occlusion of the body by its own coils, on a (length, angle) map: the spine as a string of spheres.
#include "scenes/serpent_common.glsl"
in vec2 v_uv; out vec4 o;
void main() {
    float x = v_uv.x, th = (v_uv.y * 2. - 1.) * PI;
    Spine s = spineAt(x);
    vec3 n = s.u * cos(th) + s.b * sin(th), p = s.p + n * s.r;
    float occ = 0.;
    for (int i = 0; i < 96; i++) {
        float y = (float(i) + .5) / 96.;
        if (abs(y - x) * u_len < 2.2) continue;
        vec4 q = textureLod(u_spine, vec2(y, 1. / 6.), 0.);
        vec3 d = q.xyz - p; float l2 = dot(d, d), l = sqrt(l2);
        occ += max(dot(n, d / l) * .75 + .25, 0.) * q.w * q.w / l2 * .85;
    }
    o = vec4(exp(-occ * 1.5), 0., 0., 1.);
}
