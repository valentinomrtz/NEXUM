#include "common/noise.glsl"
uniform float u_focus, u_dof, u_bright;
flat out vec3 v_col;
void main() {
    vec3 h = hash31(float(gl_VertexID) + 3.), k = hash31(float(gl_VertexID) + 700.);
    vec3 p = (h - .5) * vec3(6.5, 4., 5.) + .25 * sin(flow * .12 * (.5 + k) + k.zxy * 40.);
    gl_Position = g_viewproj * vec4(p, 1.);
    float z = gl_Position.w, coc = abs(z - u_focus) / z * (.3 + u_dof) * .016 * g_res.y, s = g_res.y * (.0016 + .0022 * h.x * h.x);
    gl_PointSize = 2. * (s + coc);
    float tw = .5 + .5 * sin(time * (.5 + k.x) + k.y * 40.);
    v_col = palCycle(k.z) * (.35 + tw * tw + 2. * hat * step(.8, k.x)) * u_bright * min(1., 6. * s * s / ((s + coc) * (s + coc))) * smoothstep(.3, 1., z);
}
