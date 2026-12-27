uniform sampler2DShadow u_shadow;
uniform mat4 u_shadow_mat;
// 1 = lit, 0 = in shadow. 12-tap rotated disc, soft.
float shadowPCF(vec3 wpos, vec3 N, float softness) {
    vec4 c = u_shadow_mat * vec4(wpos + N * .02, 1.);
    vec3 p = c.xyz / c.w * .5 + .5;
    if (any(lessThan(p, vec3(0.))) || any(greaterThan(p, vec3(1.)))) return 1.;
    float r = softness / float(textureSize(u_shadow, 0).x), s = 0.;
    float a0 = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))) * TAU;
    for (int i = 0; i < 12; i++) {
        float a = a0 + float(i) * 2.399963, d = sqrt((float(i) + .5) / 12.) * r;
        s += texture(u_shadow, vec3(p.xy + d * vec2(cos(a), sin(a)), p.z - .0012));
    }
    return s / 12.;
}
