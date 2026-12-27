in vec3 v_c; out vec4 o;
void main() { float r = length(gl_PointCoord - .5) * 2.; o = vec4(v_c * smoothstep(1., .1, r), 1.); }
