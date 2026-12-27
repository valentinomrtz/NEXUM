#include "scenes/mirrorball_common.glsl"
in vec3 in_pos, in_normal; in float in_k;
out vec3 v_pos, v_n; flat out float v_k;
void main() {
    int b = max(int(in_k), 0);
    vec3 p = in_k < 0. ? u_hero.xyz + in_pos + vec3(0., u_hero.w * .985, 0.)
           : u_ball[b].xyz + in_pos * u_ball[b].w * (b == 0 ? mix(.955, .62 + .06 * sin(in_pos.y * 5. + flow * 2.) * sin(in_pos.x * 6. - flow * 1.7), sat(u_burst.x * 1.5)) : .92);
    v_pos = p; v_n = in_normal; v_k = in_k;
    gl_Position = project(p);
}
