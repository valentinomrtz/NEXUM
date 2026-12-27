#include "scenes/mirrorball_common.glsl"
#define SHAFTS 220
out vec3 v_pos; out vec3 v_prof; flat out vec3 v_col, v_dir;
void main() {
    vec2 q = vec2[6](vec2(0,-1), vec2(1,-1), vec2(1,1), vec2(0,-1), vec2(1,1), vec2(0,1))[gl_VertexID];
    int n = gl_InstanceID; vec3 A, B, C = u_hero.xyz; vec2 w; vec3 col;
    if (n < SHAFTS) {                           // one real mirror per shaft, so shafts end on their spots
        int lamp = n % 4; float t = (float(n) + .5) / float(SHAFTS), a = float(n) * 2.399963;
        vec3 l = normalize(lampPos(lamp) - C), s = vec3(sqrt(1. - pow(1. - 2. * t, 2.)) * vec2(cos(a), sin(a)), 1. - 2. * t).xzy;
        vec3 nc = spin(u_hero_turn) * tileDir(tileAt(s, BIG), BIG, TILT), d = reflect(-l, nc);
        A = C + nc * u_hero.w; B = A + d * 10.5;
        w = vec2(.05, .36); float g = dot(nc, l);
        col = lampColor(lamp) * smoothstep(.02, .30, g) * u_amt.y * (.55 + .8 * kick + 1.3 * u_burst.w * step(.7, hash11(float(n) + floor(g_beat.z + .5)))) * (1. - .85 * u_burst.x) * .9;
    } else {                                    // the pin spots themselves
        int i = n - SHAFTS; A = lampPos(i); B = C + normalize(A - C) * u_hero.w * .9;
        w = vec2(.12, u_hero.w * .75); col = lampColor(i) * u_amt.y * 1.1;
    }
    col *= u_amt.w * (1. + u_burst.z);
    vec3 D = normalize(B - A), P = mix(A, B, q.x), S = normalize(cross(D, P - eye()) + 1e-5);
    float hw = mix(w.x, w.y, q.x);
    P += S * q.y * hw; v_pos = P; v_prof = vec3(q.y * hw, hw, q.x); v_col = col; v_dir = D;
    gl_Position = dot(col, vec3(1.)) < .004 ? vec4(2., 2., 2., 1.) : project(P);
}
