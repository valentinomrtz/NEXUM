// A particle: lit disc lying on the model's surface, stretched into a streak when it flies.
#include "common/pbr.glsl"
#include "common/noise.glsl"
uniform sampler2D u_pos, u_vel, u_na, u_nb;
uniform sampler2DShadow u_shadow;
uniform mat4 u_ma, u_mb, u_light_vp, u_shadow_mat;
uniform vec3 u_light;
uniform int u_side;
uniform float u_size, u_glow, u_blend;
flat out vec3 v_col; flat out vec4 v_shape;     // disc: view normal.xy, 0  /  streak: direction, length ratio
void main() {
    #ifdef SPARK
    int vid = gl_VertexID * 10 + 3;
    #else
    int vid = gl_VertexID;
    #endif
    ivec2 id = ivec2(vid % u_side, vid / u_side);
    vec4 P = texelFetch(u_pos, id, 0), Vl = texelFetch(u_vel, id, 0);
    vec3 p = P.xyz, h = hash31(float(vid) + .5);
    #ifdef SHADOW
    gl_Position = u_light_vp * vec4(p, 1.);
    gl_PointSize = 3.; v_col = vec3(0); v_shape = vec4(0);
    #else
    vec4 na = texelFetch(u_na, id, 0), nb = texelFetch(u_nb, id, 0);
    float s = smoothstep(.35, .75, u_blend);
    vec3 N = normalize(mix(mat3(u_ma) * na.xyz, mat3(u_mb) * nb.xyz, s) + 1e-4);
    vec3 V = normalize(g_cam_pos.xyz - p);
    bool sheet = (s > .5 ? nb.w : na.w) < 0.;
    float facing = dot(N, V), speed = length(Vl.xyz), free = sat(max(Vl.w * 1.4, speed * .35 - .15)), ao = abs(mix(na.w, nb.w, s));
    if (sheet && facing < 0.) { N = -N; facing = -facing; }

    vec4 sc = u_shadow_mat * vec4(p + N * .035 + u_light * .03, 1.); vec3 sp = sc.xyz / sc.w * .5 + .5;
    float lit = 0.;
    for (int i = 0; i < 4; i++) lit += texture(u_shadow, vec3(sp.xy + (vec2(i & 1, i >> 1) - .5) * .004 + (h.xy - .5) * .002, sp.z - .002));
    lit = mix(lit * .25, 1., free * .3);

    vec3 base = pal(sat(P.w + .10 * (h.x - .5)));
    base = mix(vec3(luma(base)), base, 1.15);
    float key = sat(dot(N, u_light) * .92 + .08) * lit, back = sat(dot(N, normalize(vec3(.8, .1, -.6))));
    vec3 H = normalize(u_light + V);
    float occ = ao * sqrt(ao);
    vec3 c = base * mix(vec3(1.), g_pal[4].rgb, .5) * key * 1.2;                             // key
    c += mix(base, g_pal[1].rgb, .6) * (.05 + .16 * sat(.5 - .5 * N.y)) * occ;               // coloured shadow side
    c += envDiffuse(N) * base * .25 * occ;
    c *= mix(1., occ, .6);
    c += mix(vec3(1.), g_pal[4].rgb, .5) * pow(sat(dot(N, H)), 40.) * lit * 1.1;
    c += mix(g_pal[2].rgb, g_pal[3].rgb, .5) * (pow(1. - sat(facing), 3.) * 1.5 + back * .9) * occ;
    c += pal(sat(P.w * .6 + .4)) * free * (.12 + .7 * u_glow) * (.35 + .65 * lit) * (.4 + 1.2 * h.x * h.x);                           // flying = incandescent
    float tw = pow(sat(sin(time * (2. + 5. * h.y) + h.z * 40.)), 24.);
    c += base * tw * hat * 9. * u_glow;
    
    if (facing < -.05 && !sheet) c = mix(base * .22 + g_pal[1].rgb * .10, c, free);          // inside of a closed surface: a dim inner light

    bool dust = hash12(vec2(id) + 37.1) > .88;
    if (dust) { c = base * (.35 + 1.3 * key + 1.6 * spec(P.w)) + base * tw * 3. * (.3 + hat); }
    gl_Position = g_viewproj * vec4(p, 1.);
    float px = g_res.y * g_proj[1][1] * .5 / gl_Position.w;
    float size = .0108 * u_size * (.65 + .7 * h.z) * (1. - .25 * free) * (dust ? .8 : 1.) * px;
    #ifdef SPARK
    size *= 5.; c = pal(sat(P.w * .6 + .4)) * .09 * u_glow * (free * 1.6 + tw * hat * 2.);
    if (free + tw * hat < .02) gl_Position = vec4(2, 2, 2, 1);
    #endif
    // Exposure-time streak in pixels
    vec4 q = g_viewproj * vec4(p - Vl.xyz * .022, 1.);
    vec2 dir = (gl_Position.xy / gl_Position.w - q.xy / q.w) * .5 * g_res.xy; float len = min(length(dir), .03 * g_res.y);
    float full = max(size, 1.) + len;
    c *= min(1., size * size) * mix(1., .55, sat(len / full));
    gl_PointSize = full;
    vec3 vn = mat3(g_view) * N;
    v_shape = len > .6 * size ? vec4(normalize(dir), size / full, 1.) : vec4(vn.xy, max(abs(vn.z), .3), 0.);
    if (size < 1.8 && v_shape.w < .5) v_shape.w = 2.;
    v_col = min(c, vec3(30.));
    #endif
}
