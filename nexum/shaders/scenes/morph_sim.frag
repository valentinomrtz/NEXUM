// Particles sprung to a (moving, morphing) target, torn off by curl noise.
#include "common/noise.glsl"
layout(location = 0) out vec4 o_pos;     // position, palette coordinate
layout(location = 1) out vec4 o_vel;     // velocity, looseness 0..1
uniform sampler2D u_pos, u_vel, u_a, u_b, u_nb;
uniform sampler3D u_curl;
uniform mat4 u_ma, u_mb;
uniform float u_blend, u_impulse, u_blast, u_calm, u_turb, u_curl_t;
uniform bool u_reset;
vec4 swirl(vec3 p, float f) { return textureLod(u_curl, p * f + vec3(0, -u_curl_t, u_curl_t * .4), 0.); }
void main() {
    ivec2 id = ivec2(gl_FragCoord.xy);
    vec4 h = vec4(hash33(vec3(id, 5.)), hash12(vec2(id) + 37.1));
    vec4 A = texelFetch(u_a, id, 0), B = texelFetch(u_b, id, 0);
    vec3 a = (u_ma * vec4(A.xyz, 1.)).xyz, b = (u_mb * vec4(B.xyz, 1.)).xyz;

    // The change sweeps through the model as a front, bottom to top, with a ragged edge
    float delay = sat(.5 + a.y * .30 + .10 * a.x + .10 * swirl(a, .35).w + .12 * (h.x - .5)) * .55;
    float s = smoothstep(0., 1., (u_blend - delay) / .45), mid = 4. * s * (1. - s);
    vec3 goal = mix(a, b, s);
    float tint = mix(A.w, B.w, s);
    if (mid > .001) {
        vec3 w = swirl(goal, .20).xyz + .5 * swirl(goal, .50).xyz;
        goal += mid * (.62 * w + vec3(-goal.z, .25, goal.x) * .55);
    }
    bool dust = h.w > .88;                                   // orbiting streams give the air depth and frame the model
    if (dust) {
        float k = floor(h.x * 3.), u = fract(h.x * 3.), an = h.y * TAU + flow * (.16 - .03 * k), g = (h.z + u - 1.);
        float r = 1.95 + .55 * k + .22 * sin(an * 2. + k * 2. + flow * .2) + g * .30;
        goal = vec3(cos(an) * r, .10 * sin(an * 3. - flow * .4 + k) + g * g * g * .6 + .06 * sin(an * 40. + u * 30.), sin(an) * r);
        goal.xy = rot(.30 - .42 * k) * goal.xy; goal.yz = rot(-.36 - .14 * k) * goal.yz;
        if (h.w > .99) goal = (vec3(h.z, u, h.y) - .5) * vec3(8., 5., 6.) + .15 * sin(flow * .2 + h * 40.).xyz;   // loose dust
        tint = sat(.15 + .35 * k + .4 * u);
    }
    if (u_reset) { o_pos = vec4(goal, tint); o_vel = vec4(0); return; }

    vec4 P = texelFetch(u_pos, id, 0), V = texelFetch(u_vel, id, 0);
    vec3 p = P.xyz, v = V.xyz; float loose = V.w, dt = min(dtime, .05);
    vec4 c1 = swirl(p, .30), c2 = swirl(p, .80);
    // Patches of the surface, not all of it, come alive with the turbulence
    float patchy = smoothstep(.3, 1.6, swirl(b, .33).w + .35 * h.x);
    if (u_impulse > 0. && !dust) {
        float k = patchy * h.y * h.y;
        v += (c2.xyz * .9 + normalize(p + 1e-3) * 1.7) * k * u_impulse * 1.5;
        loose = max(loose, k * min(u_impulse, 1.));
    }
    if (u_blast > 0.) {
        v += normalize(p + c1.xyz * .35 + 1e-3) * (1.2 + 4.2 * h.y * h.y) + c1.xyz * 1.6;
        loose = 1.;
    }
    loose *= exp(-dt * (loose > .5 && u_calm < .4 ? .2 : 2.4));
    v += (c1.xyz + .8 * c2.xyz) * dt * (u_turb * (.8 + 3.5 * patchy) + 3.5 * loose + 2.5 * (1. - u_calm));

    // Exact critically damped spring: stable for any dt
    float w = mix(11., 1.6, max(sat(loose), 1. - u_calm)) * (dust ? .4 : .8 + .4 * h.z);
    vec3 d = p - goal, q = (v + w * d) * dt; float e = exp(-w * dt);
    v = (v - w * q) * e;
    p = goal + (d + q) * e;
    v = clamp(v, -12., 12.);
    if (any(isnan(p)) || any(isnan(v)) || dot(p, p) > 400.) { p = goal; v = vec3(0); }
    o_pos = vec4(p, tint); o_vel = vec4(v, loose);
}
