#include "common/env.glsl"
float D_GGX(float nh, float a) { float a2 = a * a, d = nh * nh * (a2 - 1.) + 1.; return a2 / (PI * d * d + 1e-7); }
float V_Smith(float nv, float nl, float a) {
    float a2 = a * a;
    return .5 / (nl * sqrt(nv * nv * (1. - a2) + a2) + nv * sqrt(nl * nl * (1. - a2) + a2) + 1e-5);
}
vec3 F_Schlick(float vh, vec3 f0) { return f0 + (1. - f0) * pow(1. - vh, 5.); }

// One analytic light. `L` towards the light, `radiance` HDR colour.
vec3 directLight(vec3 N, vec3 V, vec3 L, vec3 radiance, vec3 albedo, float metal, float rough) {
    vec3 H = normalize(V + L);
    float nl = max(dot(N, L), 0.), nv = max(dot(N, V), 1e-3), nh = max(dot(N, H), 0.), vh = max(dot(V, H), 0.);
    float a = max(rough * rough, .002);
    vec3 F = F_Schlick(vh, mix(vec3(.04), albedo, metal));
    vec3 spec_ = F * min(D_GGX(nh, a) * V_Smith(nv, nl, a), 64.);
    return ((1. - F) * (1. - metal) * albedo / PI + spec_) * radiance * nl;
}
// Split-sum style environment lighting (analytic BRDF fit, no LUT).
vec3 envLight(vec3 N, vec3 V, vec3 albedo, float metal, float rough, float ao) {
    float nv = max(dot(N, V), 1e-3);
    vec3 f0 = mix(vec3(.04), albedo, metal);
    vec4 r = rough * vec4(-1., -.0275, -.572, .022) + vec4(1., .0425, 1.04, -.04);
    float a004 = min(r.x * r.x, exp2(-9.28 * nv)) * r.x + r.y;
    vec2 ab = vec2(-1.04, 1.04) * a004 + r.zw;
    vec3 R = reflect(-V, N);
    float specAO = clamp(pow(nv + ao, exp2(-16. * rough - 1.)) - 1. + ao, 0., 1.);
    return envDiffuse(N) * albedo * (1. - metal) * ao + sampleEnv(R, rough) * (f0 * ab.x + ab.y) * specAO;
}
// Thin-film interference tint (oil / soap / beetle). thickness ~ 200..900 nm.
vec3 thinFilm(float cosTheta, float thickness) {
    float d = 2. * 1.35 * thickness * sqrt(max(1. - (1. - cosTheta * cosTheta) / (1.35 * 1.35), 0.));
    return .5 + .5 * cos(TAU * d / vec3(650., 532., 450.) + PI);
}
float fresnel(vec3 N, vec3 V, float p) { return pow(1. - clamp(dot(N, V), 0., 1.), p); }
