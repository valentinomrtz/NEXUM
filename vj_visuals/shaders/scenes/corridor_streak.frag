in vec2 v_uv; in vec3 v_c; out vec4 o;
void main() { float x = v_uv.x * 2. - 1.; o = vec4(v_c * (1. - x * x) * smoothstep(0., .06, v_uv.y) * (1. - v_uv.y), 0.); }
