in vec3 v_c; out vec4 o;
void main() { vec2 p = gl_PointCoord * 2. - 1.; float d = dot(p, p); if (d > 1.) discard; o = vec4(v_c * exp(-d * 4.) * (1. - d), 0.); }
