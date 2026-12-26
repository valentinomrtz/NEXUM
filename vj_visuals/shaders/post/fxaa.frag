in vec2 v_uv; out vec4 o; uniform sampler2D u_src;
vec3 T(vec2 u) { return textureLod(u_src, u, 0.).rgb; }
float L(vec2 u) { return dot(T(u), vec3(.299, .587, .114)); }
void main() {
    vec2 p = 1. / vec2(textureSize(u_src, 0));
    float nw = L(v_uv - p), ne = L(v_uv + vec2(p.x, -p.y)), sw = L(v_uv + vec2(-p.x, p.y)), se = L(v_uv + p), m = L(v_uv);
    float lo = min(m, min(min(nw, ne), min(sw, se))), hi = max(m, max(max(nw, ne), max(sw, se)));
    if (hi - lo < max(.03, hi * .09)) { o = vec4(T(v_uv), 1.); return; }
    vec2 d = vec2(-((nw + ne) - (sw + se)), (nw + sw) - (ne + se));
    d = clamp(d / (min(abs(d.x), abs(d.y)) + max((nw + ne + sw + se) * .03125, .0078)), -8., 8.) * p;
    vec3 a = .5 * (T(v_uv + d * (1. / 3. - .5)) + T(v_uv + d * (2. / 3. - .5)));
    vec3 b = a * .5 + .25 * (T(v_uv - d * .5) + T(v_uv + d * .5));
    float lb = dot(b, vec3(.299, .587, .114));
    o = vec4(lb < lo || lb > hi ? a : b, 1.);
}
