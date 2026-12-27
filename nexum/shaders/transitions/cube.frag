// The two pictures are faces of a cube that turns; the floor below reflects them.
#include "transitions/common.glsl"
bool face(vec3 ro, vec3 rd, float a, out vec2 uv, out float facing, out float dist) {
    vec3 n = vec3(sin(a), 0., cos(a)), r = vec3(cos(a), 0., -sin(a));
    float h = u_aspect * .5, dn = dot(rd, n);
    dist = (h - dot(ro, n)) / dn;
    vec3 p = ro + rd * dist;
    uv = vec2(dot(p, r) / u_aspect, p.y) + .5;
    facing = -dn;
    return dn < 0. && uv.x >= 0. && uv.x <= 1.;
}
vec3 look(vec3 ro, vec3 rd, float a, out bool hit, out float y) {
    vec2 u, v; float fa, fb, da, db;
    bool ha = face(ro, rd, -a, u, fa, da), hb = face(ro, rd, PI * .5 - a, v, fb, db);
    hit = ha || hb;
    bool useB = hb && (!ha || db < da);
    vec2 w = useB ? v : u;
    y = w.y;
    float shade = mix(1., pow(sat(useB ? fb : fa), .8) * .9 + .12, bell(u_t));
    float seam = exp(-min(w.x, 1. - w.x) * 90.) * bell(u_t);
    return (useB ? B(w) : A(w)) * shade + mix(g_pal[2].rgb, g_pal[4].rgb, .4) * seam * 2.2;
}
void main() {
    const float F = 1.75;                                                // eye distance to the face at rest
    float a = u_t * PI * .5, k = bell(u_t);
    vec3 ro = vec3(0., .10 * k, u_aspect * .5 + F + .75 * k), rd = normalize(vec3(toP(v_uv) - vec2(0., .06 * k), -F));
    bool hit; float y;
    vec3 c = look(ro, rd, a, hit, y);
    if (!hit || y < 0. || y > 1.) {
        vec3 bg = mix(g_pal[0].rgb, palCycle(.15 + v_uv.x * .3), .10 + .22 * exp(-abs(v_uv.y - .5) * 5.)) * .6;
        c = bg;
        if (rd.y < 0.) {                                                 // floor just under the cube
            float d = (-.54 - ro.y) / rd.y;
            vec3 p = ro + rd * d;
            c = look(p, vec3(rd.x, -rd.y, rd.z), a, hit, y);
            c = hit && y > 0. && y < 1. ? mix(bg, c, .42 * exp(-y * 2.6)) : bg;
        }
    }
    o = vec4(c, 1.);
}
