// Marginal tentacles: camera-facing tapered lines, gl_InstanceID = tentacle, gl_VertexID walks the strip
#include "scenes/medusa_body.glsl"
uniform float u_count, u_segs;
out vec2 v_uv; out float v_z; flat out float v_id;
vec3 strand(float s, float th, float id) {
    float h = hash11(id * 1.37 + u_char.x);
    float ph = u_phase - s * .75;
    vec3 o; mat3 B; body(flow - s * 2.1, ph, o, B);
    vec3 p = bell(th, .97, ph, 1.);
    float L = (2.6 + 2.6 * h) * u_len;
    p.xz *= 1. - .50 * smoothstep(0., .9, s) + .12 * sin(s * 7. - u_phase * TAU + id) * s;
    p.y -= L * s;
    p += sway(s * (1. + .4 * h), th * .8 + h * .7) * 1.7;
    return o + B * p * u_place.w;
}
void main() {
    float id = float(gl_InstanceID), s = float(gl_VertexID >> 1) / u_segs, w = float(gl_VertexID & 1) * 2. - 1.;
    s *= s * .35 + .65;
    float th = (id + .5 * hash11(id)) / u_count * TAU;
    vec3 p = strand(s, th, id), q = strand(s + .01, th, id);
    vec3 t = q - p, x = normalize(cross(t, g_cam_pos.xyz - p));
    v_z = -(g_view * vec4(p, 1.)).z;
    float px = v_z * 2. / (g_proj[1][1] * resolution.y);          // never thinner than a pixel
    p += x * w * max(.030 * u_place.w * (1. - .8 * s), 1.1 * px);
    v_uv = vec2(s, w); v_id = id;
    gl_Position = g_viewproj * vec4(p, 1.);
}
