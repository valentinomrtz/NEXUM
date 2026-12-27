#include "scenes/skull_common.glsl"
in vec3 in_pos, in_normal, in_shade, in_shard_dir; in vec4 in_shard;
#ifdef SHADOW
uniform mat4 u_light;
#else
out vec3 v_pos, v_n, v_rest, v_restn; out vec4 v_mat; out float v_band, v_away;
#endif
void main() {
    vec3 p = in_pos, n = in_normal;
    float r = in_shard.w, away = shardAway(r) * (.4 + .6 * u_shatter);
    // Rigid motion of the shard about its own centre.
    float open = u_crack * (.25 + r) * .10;
    vec3 ax = normalize(cross(in_shard_dir, vec3(r - .5, .7, r * 2. - .7)));
    mat3 R = axisAngle(ax, away * (r * 5. - 1.2 + .5 * u_age * (r - .4)) + open * (r - .5) * 4.);
    vec3 c = in_shard.xyz;
    p = R * (p - c); n = R * n;
    p *= 1. - .25 * away * r;
    c += in_shard_dir * (away * (.45 + 1.15 * r * r + .06 * u_age) + open);
    c.xz = rot(away * .5 * (1.2 - r)) * c.xz;
    p += c;
    if (in_shade.z > 1.5) { p = (u_jaw * vec4(p, 1.)).xyz; n = mat3(u_jaw) * n; }
    p = (u_head * vec4(p, 1.)).xyz; n = mat3(u_head) * n;
    float band = floor(sliceBand(p.y));
    p.x += sliceShift(band);
#ifdef SHADOW
    gl_Position = u_light * vec4(p, 1.);
#else
    v_pos = p; v_n = n; v_rest = in_pos; v_restn = in_normal; v_band = band; v_away = away + open * 3.;
    v_mat = vec4(in_shade.xy, mod(in_shade.z, 2.), r);
    gl_Position = g_viewproj * vec4(p, 1.);
#endif
}
