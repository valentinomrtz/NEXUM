#include "scenes/lasers_common.glsl"
in vec3 v_pos; in vec2 v_polar; flat in vec4 v_col; flat in vec3 v_axis; out vec4 o;
void main() {
    if (v_pos.y < 0.) discard;
    vec3 E = eye() - v_pos; float d = length(E); E /= d;
    float graze = min(1. / (abs(dot(E, normalize(v_axis))) + .10), 7.);     // seen edge-on, a sheet is a blade
    float h = texture(u_smoke, v_pos * .055 + vec3(.012, -.02, .03) * flow).r;
    float g = texture(u_smoke, v_pos * .19 + vec3(-.03, .02, .05) * flow).r;
    float w = pow(h * .62 + g * .48, 5.) * 14.;                             // liquid sky filaments
    w = mix(.9, w, .4 + .6 * u_ctl.w);
    float cells = .55 + .45 * smoothstep(-.2, .3, sin(v_polar.x * 34. + u_ctl.x * 2.5));
    float edge = exp(-abs(1. - abs(v_polar.x)) * 90.) * 2.5;
    float fall = 1. / (1. + v_polar.y * .10) * smoothstep(1., 5., d) * exp(-d * .012);
    o = vec4(v_col.rgb * (w * cells + edge) * fall * graze * .13, 0.);
}
