#include "scenes/foundry_common.glsl"
in vec3 in_pos, in_normal; in vec2 in_uv; in vec4 in_a, in_b;
uniform float u_kind, u_ram[PRESSES];
#ifdef DEPTH
uniform mat4 u_vp;
#endif
out vec3 v_pos, v_n, v_obj, v_on; out vec2 v_uv; flat out float v_id;
void main() {
    vec3 p = in_pos, n = in_normal;
    int id = int(in_b.z);
    if (u_kind == 1.) p.y += u_ram[id];
    if (u_kind == 2.) {                        // the ingot squashes under the die
        float sq = exp(-max(u_ram[id], 0.) * 5.);
        p.xz *= 1. + .22 * sq; p.y = 1.62 + (p.y - 1.62) * (1.5 - .7 * sq);
    }
    float cr = cos(in_b.y), sr = sin(in_b.y), cy = cos(in_b.x), sy = sin(in_b.x);
    mat2 R = mat2(cr, sr, -sr, cr);
    p.xy = R * p.xy; n.xy = R * n.xy;
    p.xz = vec2(cy * p.x + sy * p.z, -sy * p.x + cy * p.z);
    n.xz = vec2(cy * n.x + sy * n.z, -sy * n.x + cy * n.z);
    p = p * in_a.w + in_a.xyz;
    if (u_kind == 4.) {                        // chains swing, and the impact runs down them
        float l = in_b.w * .24, ph = in_a.x * 3. + in_a.z;
        p.x += l * (.035 * sin(u_sway.x * .9 + ph) + .02 * u_sway.y * sin(u_since * 11. - l * 1.2));
        p.z += l * .03 * sin(u_sway.x * .7 + ph * 1.7) + .05 * u_sway.y * sin(u_since * 17. - l * 2.);
    }
    v_pos = p; v_n = n; v_obj = in_pos * (u_kind == 3. ? in_a.w : 1.) + in_a.xyz * .37; v_on = in_normal; v_uv = in_uv; v_id = in_b.z;
#ifdef DEPTH
    gl_Position = u_vp * vec4(p, 1.);
#else
    gl_Position = project(p);
#endif
}
