// Shared by the grains and the light they throw on the plate.
vec3 grainColor(vec3 p, float heat, float id) {
    float r = length(p.xz);
    vec3 c = pal(sat(.12 + .55 * r + .25 * (hash11(id) - .5)));
    c = mix(c, pal(sat(.95 - .6 * r)), sat(heat * .7) * .7);
    return c * (.65 + 1.2 * spec(.05 + .85 * r));
}
