// The room as a mirror sees it: lamps, a moving LED wall, velvet glow.
vec3 club(vec3 r, float h) {
    vec3 c = sampleEnv(r, .04) * .5;
    float a = atan(r.x, r.z);
    for (int i = 0; i < 4; i++) {
        float d = dot(r, normalize(lampPos(i) - u_hero.xyz));
        c += lampColor(i) * (smoothstep(.982, .992, d) * 34. + .7 * pow(sat(d), 24.));
    }
    float col = floor(a / TAU * 28.), bar = smoothstep(.5, .38, abs(fract(a / TAU * 28.) - .5));
    float lvl = spec(hash11(col + 40.) * .9), wall = smoothstep(lvl * .9 + .08, lvl * .9, abs(r.y - .05));
    c += palCycle(col / 28. * 2. + flow * .06) * bar * wall * 2.4;
    c += g_pal[1].rgb * .10 * (1. - abs(r.y));
    return c;
}
