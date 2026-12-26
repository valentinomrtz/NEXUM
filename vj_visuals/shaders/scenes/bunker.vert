in vec3 in_pos, in_normal; in vec2 in_uv;
in vec4 in_m0, in_m1, in_m2, in_i;
uniform float u_flip;
#ifdef DEPTH
uniform mat4 u_vp;
#endif
out vec3 v_pos, v_n, v_obj; out vec2 v_uv; out vec4 v_i;
void main() {
    vec4 p = vec4(in_pos, 1.);
    v_pos = vec3(dot(in_m0, p), dot(in_m1, p), dot(in_m2, p));
    v_n = vec3(dot(in_m0.xyz, in_normal), dot(in_m1.xyz, in_normal), dot(in_m2.xyz, in_normal));
    v_obj = in_pos; v_uv = in_uv; v_i = in_i;
#ifdef DEPTH
    gl_Position = u_vp * vec4(v_pos, 1.);
#else
    vec3 q = v_pos;
    if (u_flip < 0.) q.y = 2. * -4.1 - q.y;
    gl_Position = g_viewproj * vec4(q, 1.);
#endif
}
