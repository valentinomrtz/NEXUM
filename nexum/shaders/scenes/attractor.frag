in vec3 v_col; in float v_x; out vec4 o;
void main() { float k = 1. - v_x * v_x; o = vec4(v_col * k * k * 1.6, 0.); }
