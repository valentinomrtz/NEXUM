uniform float u_kind, u_flip, u_end;
out vec3 v_pos;
void main() {
    vec2 q = vec2[6](vec2(-1,-1), vec2(1,-1), vec2(1,1), vec2(-1,-1), vec2(1,1), vec2(-1,1))[gl_VertexID];
    if (u_kind < .5) v_pos = vec3(q.x * 14., -4.1, -30. + q.y * 40.);
    else v_pos = vec3(q.x * 2.4, q.y * 2.4, u_end - .5);
    vec3 p = v_pos; if (u_kind > .5 && u_flip < 0.) p.y = 2. * -4.1 - p.y;
    gl_Position = g_viewproj * vec4(p, 1.);
}
