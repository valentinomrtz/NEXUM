in vec2 v_uv; out vec4 o; uniform sampler2D u_src;
void main() { o = textureLod(u_src, v_uv, 0.); }
