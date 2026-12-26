// Final blit to the projector window: 4-corner pin, edge blend, flip.
in vec2 v_uv; out vec4 o;
uniform sampler2D u_src; uniform mat3 u_warp; uniform vec2 u_flip; uniform float u_feather;
void main() {
    vec3 q = u_warp * vec3(v_uv, 1.); vec2 uv = q.xy / q.z;
    vec2 e = min(uv, 1. - uv);
    float m = u_feather > 0. ? smoothstep(0., u_feather, e.x) * smoothstep(0., u_feather, e.y) : step(0., min(e.x, e.y));
    if (q.z <= 0.) m = 0.;
    uv = mix(uv, 1. - uv, u_flip);
    o = vec4(texture(u_src, clamp(uv, 0., 1.)).rgb * m, 1.);
}
