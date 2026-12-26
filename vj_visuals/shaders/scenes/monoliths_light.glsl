uniform vec3 u_orb; uniform float u_orb_power, u_kick;
vec3 orbColor() { return mix(g_pal[1].rgb, g_pal[4].rgb, .10) * u_orb_power * (1.1 + .5 * bass + 1.1 * u_kick + .9 * buildup + 1.2 * drop); }
vec3 horizonColor(vec3 rd) {
    float h = abs(rd.y);
    vec3 c = mix(mix(g_pal[1].rgb, g_pal[2].rgb, .5 + .5 * rd.x) * .20, g_pal[0].rgb + g_pal[3].rgb * .02, smoothstep(0., .55, h));
    return c * (.8 + .4 * bass + .5 * drop);
}
