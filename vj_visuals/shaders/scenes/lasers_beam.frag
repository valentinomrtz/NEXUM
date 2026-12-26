#include "scenes/lasers_common.glsl"
in vec3 v_pos; in vec4 v_prof; flat in vec4 v_col; flat in vec3 v_dir, v_org; out vec4 o;
void main() {
    if (v_pos.y < 0.) discard;
    vec3 E = eye() - v_pos; float d = length(E);
    float x = abs(v_prof.x), hw = v_prof.y, s = v_prof.w;
    float forward = phaseHG(dot(v_dir, E / d), .5);       // light coming at you scatters much more
    float fade = exp(-d * .016) * smoothstep(.4, 3.5, d);
    float h = hazeAt(v_pos) * mix(1., .35 + 1.5 * texture(u_smoke, v_pos * .37 + vec3(.05, -.04, .06) * flow).r, u_ctl.w);
    vec3 c;
    if (v_col.a > .5) {
        float core = max(.028, v_prof.z);
        float line = exp(-x * x / (core * core)) * .028 / core;
        float halo = .05 * pow(sat(1. - x / hw), 2.);
        c = (v_col.rgb * (line * 2.6 + halo * 1.6) + g_pal[4].rgb * luma(v_col.rgb) * pow(line, 3.) * .5) * (.08 + 1.25 * h) * exp(-s * .012);
        c += v_col.rgb * exp(-s * 1.6) * line * 6.;       // hot exit aperture
    } else {
        float r = x / hw; r = exp(-r * r * 3.5) * (1. - smoothstep(.7, 1., r));
        c = v_col.rgb * r * h * .55 * exp(-s * .07) * (.3 / hw + .25);
        c += v_col.rgb * exp(-s * 2.5) * r * 5.;
    }
    c *= .22 + .78 * smoothstep(2.5, 11., length(v_pos - u_crystal));      // do not bury the stone in white
    o = vec4(c * mix(.45, 1.6, sat(forward * .4)) * fade, 0.);
}
