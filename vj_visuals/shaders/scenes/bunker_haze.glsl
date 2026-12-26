// Helpers for low-resolution volumetric passes (see Haze in scenes/bunker.py).
uniform sampler2D u_depth;
float bayer4(vec2 p) {
    ivec2 i = ivec2(p) & 3;
    return (float[16](0., 8., 2., 10., 12., 4., 14., 6., 3., 11., 1., 9., 15., 7., 13., 5.)[i.y * 4 + i.x] + .5) / 16.;
}
// World distance from the camera to the surface behind this pixel.
float sceneDist(vec2 uv, vec3 ro) {
    vec4 p = g_inv_viewproj * vec4(vec3(uv, textureLod(u_depth, uv, 0.).r) * 2. - 1., 1.);
    return length(p.xyz / p.w - ro);
}
float phaseHG(float c, float g) { float g2 = g * g; return (1. - g2) / pow(1. + g2 - 2. * g * c, 1.5) * .25; }
