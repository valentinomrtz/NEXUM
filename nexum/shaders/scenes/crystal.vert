#include "common/noise.glsl"
in vec3 in_pos, in_normal; in vec2 in_uv;
uniform sampler2D u_pieces, u_solids;
uniform mat4 u_model;
uniform float u_burst, u_shards, u_age;
centroid out vec3 v_rest, v_world;
invariant gl_Position;
flat out mat3 v_rot;         // rest space -> world
flat out vec3 v_eye;         // camera in rest space
flat out ivec3 v_id;         // piece, face, solid
flat out vec4 v_state;       // opening of this piece, band, is free shard, random
const int P = 20;
mat3 axisRot(vec3 u, float a) {
    float c = cos(a), s = sin(a), t = 1. - c;
    return mat3(t*u.x*u.x+c, t*u.x*u.y+s*u.z, t*u.x*u.z-s*u.y, t*u.x*u.y-s*u.z, t*u.y*u.y+c, t*u.y*u.z+s*u.x, t*u.x*u.z+s*u.y, t*u.y*u.z-s*u.x, t*u.z*u.z+c);
}
void main() {
    int id = int(in_uv.x + .5);
    vec4 cen = texelFetch(u_pieces, ivec2(P, id), 0), rnd = texelFetch(u_pieces, ivec2(P + 1, id), 0);
    vec4 inf = texelFetch(u_pieces, ivec2(P + 2, id), 0);
    int sid = int(cen.w + .5);
    vec4 base = texelFetch(u_solids, ivec2(P, sid), 0), tip = texelFetch(u_solids, ivec2(P + 1, sid), 0);
    vec3 axis = normalize(tip.xyz - base.xyz);
    float h = hash11(float(sid) * 7.3 + 1.), band = .04 + .88 * fract(float(sid) * .618);
    mat3 M = mat3(u_model), R; vec3 c;                   // piece centre, in cluster space
    float open = 0.;
    if (inf.z < .5) {
        open = u_burst * smoothstep(0., .25 + .3 * rnd.w, u_burst);
        R = axisRot(rnd.xyz, open * (1.5 + 4. * inf.w + .8 * min(u_age, 8.)));
        vec3 out_ = normalize(cen.xyz + .35 * rnd.xyz);
        c = cen.xyz + out_ * open * (1.1 + 2.9 * rnd.w * rnd.w) + rnd.yzx * open * .4;
        c += axis * (.02 + .20 * spec(band)) * (sid == 0 ? .5 : 1.) - axis * .06;      // each point thrusts out on its own band
    } else {
        float a = h * TAU + flow * (.10 + .16 * rnd.w), rad = 2.9 + 2.4 * inf.w + 1.2 * u_burst + .10 * kick;
        vec3 o = vec3(cos(a) * rad, (rnd.x * .9) + .25 * sin(a * 2. + h * 9.), sin(a) * rad);
        c = axisRot(normalize(vec3(.35, 0., .2)), .55) * o + vec3(0., .3, 0.);
        R = axisRot(rnd.xyz, flow * (.3 + .8 * rnd.w) + h * 9.);
        R *= smoothstep(0., .08, u_shards - fract(float(sid) * .381) * .92);        // grows in with the knob
    }
    float s = length(u_model[0].xyz);
    mat3 MR = M * R;
    vec3 w = MR * (in_pos - cen.xyz * step(inf.z, .5)) + (u_model * vec4(c, 1.)).xyz;
    v_rot = MR / s;
    v_eye = transpose(MR) * (g_cam_pos.xyz - (u_model * vec4(c, 1.)).xyz) / max(dot(MR[0], MR[0]), 1e-6) + cen.xyz * step(inf.z, .5);
    v_rest = in_pos; v_world = w;
    v_id = ivec3(id, int(in_uv.y + .5), sid);
    v_state = vec4(open, band, inf.z, rnd.w);
    gl_Position = g_viewproj * vec4(w, 1.);
}
