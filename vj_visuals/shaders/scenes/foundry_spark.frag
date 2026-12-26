in vec2 v_q; flat in vec3 v_col; out vec4 o;
void main() { o = vec4(v_col * (1. - v_q.y * v_q.y) * smoothstep(0., .8, v_q.x), 0.); }
