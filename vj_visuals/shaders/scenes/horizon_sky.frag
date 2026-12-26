#include "scenes/horizon_common.glsl"
in vec2 v_uv; out vec4 o;
void main() {
    vec3 ro, rd; cameraRay(v_uv, ro, rd);
    vec3 c = skyColor(rd);
    // stars
    vec3 q = rd * 190.; vec3 id = floor(q);
    float s = hash13(id); vec3 f = fract(q) - .5;
    c += g_pal[4].rgb * step(.9965, s) * smoothstep(.32, .0, length(f)) * smoothstep(.12, .4, rd.y) * (1. + 4. * highs * fract(s * 91.7)) * 2.;
    // sun disc sliced by the spectrum
    vec3 x = normalize(cross(vec3(0, 1, 0), SUN)), y = cross(SUN, x);
    vec2 p = vec2(dot(rd, x), dot(rd, y)) / max(dot(rd, SUN), .001) / (.30 + .015 * kick);
    float r = length(p);
    float aa = 1.5 * fwidth(r);
    float disc = smoothstep(1. + aa, 1. - aa, r) * step(0., dot(rd, SUN));
    float yy = p.y * .5 + .5;
    float bars = fract(yy * 11. - flow * .25), th = mix(.62, .0, smoothstep(.0, .62, yy)) ;
    float slit = smoothstep(th - .04, th + .04, abs(bars - .5) * 2.);
    vec3 sc = mix(g_pal[1].rgb, mix(g_pal[2].rgb, g_pal[4].rgb, .45), smoothstep(.0, 1., yy)) * (2.0 + 1.6 * kick);
    c = mix(c, sc, disc * slit * u_sun * 1.3 > 1. ? 1. : disc * slit * min(1., u_sun * 1.3));
    c += g_pal[2].rgb * exp(-abs(r - 1.) * 9.) * .5 * u_sun;
    float an = atan(p.y, p.x);
    float rays = pow(.5 + .5 * noise(vec3(cos(an) * 3., sin(an) * 3., flow * .4)), 2.) * exp(-max(r - 1., 0.) * .9) * step(1., r);
    c += mix(g_pal[1].rgb, g_pal[4].rgb, .35) * rays * (.15 * energy + .9 * buildup + 2.6 * drop) * u_sun;
    o = vec4(c, 1.);
}
