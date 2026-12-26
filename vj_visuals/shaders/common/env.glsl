// Image-based lighting from the engine's procedural environment (equirect,
// HDR, palette-tinted, mips = roughness). Reflections are what sell 3D.
uniform sampler2D u_env;
vec2 envUV(vec3 d) { return vec2(atan(d.x, d.z) / TAU + .5, acos(clamp(d.y, -1., 1.)) / PI); }
vec3 sampleEnv(vec3 dir, float rough) { return textureLod(u_env, envUV(dir), sqrt(clamp(rough, 0., 1.)) * 7.) .rgb * g_misc.y; }
vec3 envDiffuse(vec3 n) { return textureLod(u_env, envUV(n), 7.5).rgb * g_misc.y; }
