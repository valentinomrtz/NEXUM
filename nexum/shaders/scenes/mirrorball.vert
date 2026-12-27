#include "scenes/mirrorball_common.glsl"
in vec3 in_pos, in_normal; in vec2 in_uv; in vec4 in_i;
out vec3 v_pos, v_n; out vec2 v_uv; flat out vec4 v_t;
mat3 axisRot(vec3 a, float t) { float c = cos(t), s = sin(t), k = 1. - c;
    return mat3(k * a.x * a.x + c, k * a.x * a.y + s * a.z, k * a.x * a.z - s * a.y, k * a.x * a.y - s * a.z, k * a.y * a.y + c, k * a.y * a.z + s * a.x,
                k * a.x * a.z + s * a.y, k * a.y * a.z - s * a.x, k * a.z * a.z + c); }
float ease(float x) { x = sat(x); return x * x * x * (x * (6. * x - 15.) + 10.); }
void main() {
    int b = int(in_i.w); float rows = in_i.z, R = u_ball[b].w;
    mat3 M = spin(u_turn[b]);
    vec3 flat_ = tileDir(in_i.xy, rows, 0.), nt = tileDir(in_i.xy, rows, b == 0 ? TILT : .06);
    vec3 X = normalize(cross(vec3(0, 1, 0), nt)), Y = cross(nt, X);
    mat3 T = mat3(X, Y, nt);
    float h = hash12(in_i.xy + 5.), h2 = hash12(in_i.yx + 9.), half_ = PI / rows * .5 * .95;
    // A full turn of the tiles in a spiral band, sweeping from the crown to the base after each kick.
    float lat = (in_i.x + .5) / rows, lon = (in_i.y + .5) / rowTiles(in_i.x, rows);
    float turn = 0., pop = 0.;
    for (int k = 0; k < 2; k++) {
        float ago = g_beat.x + (k == 0 ? 1. : 0.), bt = g_beat.z - (k == 0 ? 1. : 0.);
        float band = step(abs(fract(lon * 2. + lat * 1.5 + bt * .31) - .5), .05 + .24 * u_wave.z);
        float x = (ago - lat * .75 - .1 * h) / .62;
        turn += ease(x) * TAU * band * u_wave[k]; pop += band * u_wave[k] * sin(PI * sat(x));
    }
    // Shatter: outwards and swirling, every tile tumbling; all of it vanishes with u_burst.x.
    float s = b == 0 ? u_burst.x : 0.;
    vec3 ax = normalize(hash33(vec3(in_i.xy, 2.)) - .5);
    mat3 S = axisRot(ax, s * (3. + 9. * h) * (1. + .12 * u_burst.y)) * axisRot(X, turn);
    vec3 local = S * (T * (in_pos * half_ * (1. + .7 * s)));
    float reach = s * (.5 + 3.2 * h * h2 + 1.2 * h2) + pop * .05 + .035 * u_burst.z * sin(time * 23. + h * 60.) * u_burst.z;
    vec3 c = flat_ * (1. + reach);
    float sw = s * (.5 * h - .1 + .12 * u_burst.y); c.xz = mat2(cos(sw), sin(sw), -sin(sw), cos(sw)) * c.xz;
    vec3 p = u_ball[b].xyz + M * (c + local) * R;
    p.y += s * .5 * sin(u_burst.y * 1.3 + h * 20.) * h2;
    v_pos = p; v_n = M * (S * (T * in_normal)); v_uv = in_uv; v_t = vec4(h, h2, in_normal.z, b);
    gl_Position = project(p);
}
