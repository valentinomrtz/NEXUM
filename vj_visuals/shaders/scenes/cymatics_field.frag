// Standing wave of the plate: xyz = psi, dpsi/dx, dpsi/dz over the square [-1,1]^2.
in vec2 v_uv; out vec4 o;
uniform sampler2D u_bessel;          // rows = order, x = argument 0..60, rg = J, J'
uniform vec4 u_a[5], u_b[5];         // kind, n, k (or m), weight
uniform float u_blend, u_scale, u_spin;
vec2 J(float n, float x) { return textureLod(u_bessel, vec2((x / 60. * 1023. + .5) / 1024., (n + .5) / 26.), 0.).rg; }
vec3 mode(vec4 m, vec2 p, float r, float th) {
    if (m.x < .5) {                  // circular membrane: J_n(kr) cos(n theta)
        float k = m.z * (u_scale * .8 + .2), c = cos(m.y * th), s = sin(m.y * th);
        vec2 j = J(m.y, k * r);
        float dr = k * j.y * c, dt = -m.y * j.x * s / max(r, 1e-3);
        vec2 e = p / max(r, 1e-3);
        return m.w * vec3(j.x * c, dr * e + dt * vec2(-e.y, e.x));
    }
    vec2 q = p * PI * .5 * (.55 + u_scale), a = q * m.y, b = q * m.z;   // free square plate: cos cos + cos cos
    float s = PI * .5 * (.55 + u_scale);
    float v = cos(a.x) * cos(b.y) + cos(b.x) * cos(a.y);
    vec2 d = -s * vec2(m.y * sin(a.x) * cos(b.y) + m.z * sin(b.x) * cos(a.y),
                       m.z * cos(a.x) * sin(b.y) + m.y * cos(b.x) * sin(a.y));
    return m.w * .5 * vec3(v, d);
}
void main() {
    vec2 p = v_uv * 2. - 1., q = p * rot(u_spin);
    float r = length(q), th = atan(q.y, q.x);
    vec3 A = vec3(0), B = vec3(0);
    for (int i = 0; i < 5; i++) { A += mode(u_a[i], q, r, th); B += mode(u_b[i], q, r, th); }
    vec3 f = mix(A, B, u_blend);
    f.yz = rot(u_spin) * f.yz;       // gradient back to plate space
    o = vec4(f, 1.);
}
