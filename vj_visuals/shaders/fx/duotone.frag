// Exposure remapped through the palette: shadow -> primary -> secondary -> accent -> highlight.
#include "fx/common.glsl"
void main() {
    vec3 c = S(v_uv);
    float l = luma(c), x = sat(log2(1. + l * 14.) / 4.6);
    vec3 d = mix(g_pal[0].rgb * .6, g_pal[1].rgb, smoothstep(.0, .34, x));
    d = mix(d, g_pal[2].rgb, smoothstep(.30, .62, x));
    d = mix(d, g_pal[3].rgb, smoothstep(.60, .84, x));
    d = mix(d, g_pal[4].rgb, smoothstep(.86, 1., x));
    d *= (.35 + 1.1 * x) * max(1., l * .8);                    // keep HDR highlights
    o = vec4(mix(c, d, u_amt), 1.);
}
