in vec3 v_c; out vec4 o;
void main() { float r = length(gl_PointCoord - .5) * 2.; r = max(1. - r, 0.); o = vec4(v_c * r * r * 1.6, 1.); }
