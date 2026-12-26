// Scanned laser planes ("liquid sky"): a fan of 20 slivers from one projector.
#include "scenes/lasers_common.glsl"
out vec3 v_pos; out vec2 v_polar; flat out vec4 v_col; flat out vec3 v_axis;
void main() {
    float k = float(gl_InstanceID), seg = float(gl_VertexID / 6);
    vec2 q = vec2[6](vec2(0,0), vec2(1,0), vec2(1,1), vec2(0,0), vec2(1,1), vec2(0,1))[gl_VertexID % 6];
    float s = mod(k, 2.) * 2. - 1., tier = floor(k * .5), ph = u_ctl.x;
    vec3 A = vec3(s * (tier < 1. ? 3. : 9.5 - tier), tier < 1. ? 2.2 : 1. + 4.5 * tier, -21. + 3. * tier);
    float open = mix(.30, .75, .5 + .5 * sin(ph * .47 + tier * 1.9 + s)) * u_ctl.z * (1. - .8 * u_ctl.y);
    float a = ((seg + q.y) / 20. * 2. - 1.) * open;
    vec3 F = normalize(vec3(-s * (.18 + .16 * tier) + .12 * sin(ph * .4 + k), .16 + .13 * sin(ph * .55 + tier * 2.1) - .03 * tier, 1.));
    F = normalize(mix(F, normalize(u_crystal - A), u_ctl.y * .6));
    float roll = s * (.18 + .55 * sin(ph * .31 + tier * 2.));
    vec3 X = normalize(cross(vec3(0, 1, 0), F)), Y = cross(F, X);
    X = cos(roll) * X + sin(roll) * Y;
    float R = 42. * q.x + .02;
    v_pos = A + (F * cos(a) + X * sin(a)) * R;
    v_axis = cross(F, X); v_polar = vec2(a / open, R);
    v_col = vec4(palCycle(tier * .23 + .12 * s + .15 + floor(g_beat.z / 16.) * .21) * u_amt.y * u_amt.w, k);
    gl_Position = project(v_pos);
}
