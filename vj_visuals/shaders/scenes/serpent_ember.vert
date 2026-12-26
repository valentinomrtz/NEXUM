// First two thirds: the breath, thrown out of the mouth on the drop. The rest: dust hanging around the coils.
#include "scenes/serpent_common.glsl"
out vec3 v_c;
void main() {
    int id = gl_VertexID;
    vec3 h = hash31(float(id) * 1.13), g = hash31(float(id) * 2.71 + 9.), p; float b, size;
    if (id < 6000) {
        float life = 1.1 + h.x, born = h.y * 2.3, t = u_drop_age - born, k = t / life;
        vec3 mouth = (u_head * vec4(0., -.07 - .12 * u_jaw, .80, 1.)).xyz, f = normalize(u_head[2].xyz);
        vec3 d = normalize(f + (g - .5) * .42);
        p = mouth + d * (1. - exp(-t * 1.8)) * (2.5 + 2.5 * h.z) + curl(mouth * .3 + d * 2. + t * .5) * .35 * t * t * .6;
        b = k > 0. && k < 1. ? smoothstep(0., .06, k) * pow(1. - k, 1.5) * .55 : 0.;
        size = .05 + .16 * k;
        v_c = mix(g_pal[4].rgb, mix(g_pal[2].rgb, g_pal[1].rgb, h.z), sat(k * 3. + .1));
    } else {
        p = (h - .5) * vec3(13., 8., 13.) + curl(h * 4. + flow * .05) * .8;
        p.y = mod(p.y + flow * .12 * (.3 + g.x) + 4., 8.) - 4.;
        b = (.25 + 1.6 * hat * step(.75, g.y) + .5 * u_hot) * (.3 + g.z);
        size = .016 * (.5 + g.x);
        v_c = palCycle(g.y);
    }
    EMIT(p);
    float px = size * resolution.y * g_proj[1][1] / max(gl_Position.w, .4);
    gl_PointSize = clamp(px, 1.2, 40.);
    v_c *= b * smoothstep(.4, 1.6, gl_Position.w) * min(1., px);
    if (b < .005) gl_Position = vec4(2., 2., 2., 1.);
}
