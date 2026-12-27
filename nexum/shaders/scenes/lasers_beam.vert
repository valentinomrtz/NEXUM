#include "scenes/lasers_common.glsl"
out vec3 v_pos; out vec4 v_prof; flat out vec4 v_col; flat out vec3 v_dir, v_org;
const float N = 288., PER = 12.;
// Endpoints of beam i in formation f. 24 projectors with 12 beams each.
void form(int f, float i, out vec3 A, out vec3 B) {
    float u = floor(i / PER), v = (mod(i, PER) + .5) / PER * 2. - 1., un = (u + .5) / 24. * 2. - 1.;
    float ph = u_ctl.x, sp = u_ctl.z, side = mod(u, 2.) * 2. - 1.;
    if (f == 0) {                                   // crossing fans from the stage front
        A = vec3(un * 11., .25, -20. + 7. * abs(un));
        float a = v * .62 * sp + .55 * sin(ph * .9 + u * .52), b = .30 + .28 * sin(ph * .6 + u * .26);
        B = A + 60. * vec3(sin(a) * cos(b), cos(a) * cos(b), sin(b) + .15);
    } else if (f == 1) {                            // two counter-twisted hyperboloids: a tunnel you stand in
        float a = i / N * TAU * 2. + ph * .22 * side;
        a = floor(a / TAU * 48.) * TAU / 48. + side * ph * .22;
        float tw = side * (1.5 + .7 * sin(ph * .33)) * sp;
        A = vec3(9. * vec2(cos(a), sin(a)) + vec2(0., 7.), -36.);
        B = vec3((6.5 + 2. * sin(ph * .4)) * vec2(cos(a + tw), sin(a + tw)) + vec2(0., 4.), 14.);
    } else if (f == 2) {                            // lattice walls between the side towers
        float row = floor(u * .5);
        A = vec3(side * 11.5, .5 + 13. * fract((mod(i, PER) + .5) / PER + ph * .035 * side), 1. - row * 2.7);
        B = vec3(-side * 11.5, A.y + 9. * sp * sin(ph * .5 + row * .35), A.z - 3. * sin(ph * .3));
        B = A + (B - A) * 1.6;
    } else if (f == 3) {                            // the stone splits light in all directions
        float t = (i + .5) / N, a = i * 2.399963 + ph * .15, y = 1. - 2. * t;
        float lobe = .5 + .5 * sin(ph * .7 + u * 1.3);
        A = u_crystal;
        vec3 d = vec3(sqrt(1. - y * y) * vec2(cos(a), sin(a)), y).xzy;
        d.yz = rot(ph * .13) * d.yz; d = normalize(mix(d, sign(d) * pow(abs(d), vec3(1.5)), .4 * lobe));
        B = A + d * 45. * u_form.w;
    } else {                                        // vault: ribs of light meeting over the nave
        float z = 6. - 2.2 * mod(u * .5 + v * .5 + ph * .18, 12.) * 1.6;
        float h = mod(i, PER) / PER;
        A = vec3(side * 10.8, .2, z);
        B = A + vec3(-side * (9. + 14. * h * sp), 13. + 5. * sin(ph * .4 + z * .2), -8. * sin(ph * .37 + h * 3.)) * 3.;
    }
}
void main() {
    float i = float(gl_InstanceID);
    vec2 q = vec2[6](vec2(0,-1), vec2(1,-1), vec2(1,1), vec2(0,-1), vec2(1,1), vec2(0,1))[gl_VertexID];
    vec3 A, B; vec2 w; float power;
    bool head = i >= N;
    if (!head) {
        vec3 A1, B1; form(int(u_form.x), i, A, B); form(int(u_form.y), i, A1, B1);
        float m = sat(u_form.z * 1.6 - .6 * hash11(floor(i / PER) + .5)); m = m * m * (3. - 2. * m);
        A = mix(A, A1, m); B = mix(B, B1, m);
        float cv = sat(u_ctl.y * 1.5 - .5 * hash11(i * 1.7)); cv = cv * cv * (3. - 2. * cv);
        B = mix(B, u_crystal, cv);                  // build-up: everything ends up aimed at the stone
        float t = hash11(i * 3.1) * PI, k9 = mod(i, 9.);                     // ...from all over the vault
        A = mix(A, vec3(cos(t) * 11.2, .4 + 15.5 * pow(sin(t), .75), 7. - 5.5 * k9), cv);
        w = vec2(.20, .26 + .35 * u_burst);
        power = step(hash11(floor(i * .5) + 9.), .25 + .85 * u_amt.x) * 1.0;
        float u = floor(i / PER), pat = hist(fract(u * .137 + .1), 0.);
        power = max(power, step(hash11(i + 5.), buildup)) * (.40 + .8 * pat + 2.4 * u_burst + 1.3 * buildup) * mix(u_form.x < .5 ? .7 : 1., u_form.y < .5 ? .7 : 1., m);
        float cidx = fract(u / 24. * 2. + floor(g_beat.z / 16.) * .29 + snare * .0);
        v_col = vec4(mix(palCycle(cidx * .7 + .05), g_pal[4].rgb, .03), 1.);
    } else {                                        // moving heads hanging from the arches
        float k = i - N, s = mod(k, 2.) * 2. - 1., row = floor(k / 4.), hi = mod(floor(k / 2.), 2.);
        A = vec3(s * mix(9.6, 5.2, hi), mix(9.8, 14.6, hi), 1.5 - 5.5 * row);
        float ph = u_ctl.x * .8 + row * .55;
        vec3 aim = vec3(s * (2. + 7. * sin(ph + hi * 2.)), 0., A.z + 3. + 6. * cos(ph * .8 + hi));
        aim = mix(aim, u_crystal, u_ctl.y * u_ctl.y);
        B = A + normalize(aim - A) * 26.;
        w = vec2(.16, 2.1); power = u_amt.z * (.35 + .65 * g_hits.x * step(.5, mod(row + g_beat.z, 2.)));
        v_col = vec4(palCycle(row * .13 + hi * .3 + .1), 0.);
    }
    vec3 D = B - A; float L = length(D); D /= max(L, 1e-3);
    vec3 P = mix(A, B, q.x), side_ = cross(D, P - eye());
    side_ /= max(length(side_), 1e-4);
    float px = 1.3 * length(P - eye()) * g_res.w, hw = max(mix(w.x, w.y, q.x), px * 4.);
    P += side_ * q.y * hw;
    v_pos = P; v_prof = vec4(q.y * hw, hw, px, L * q.x);
    v_col.rgb *= power * u_amt.w; v_dir = D; v_org = A;
    gl_Position = project(P);
    if (power < .01 || L < .05) gl_Position = vec4(2., 2., 2., 1.);
}
