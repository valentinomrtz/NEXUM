in vec3 v_c; out vec4 o;
void main() { float r = length(gl_PointCoord - .5) * 2.; o = vec4(v_c * (exp(-r * r * 7.) * 1.5 + .12 * smoothstep(1., .85, r)), 1.); }
