// When each cell of A leaves, as a front from left to right broken up by noise. Times are in units where the whole
// transition lasts 1 + LIFE, so the last particle dies exactly at t = 1.
uniform vec2 u_grid;
const float LIFE = .60;
float launch(vec2 uv, float h) { return sat(.74 * uv.x + .13 + .42 * noise(vec3(uv * vec2(5., 3.5), u_seed)) + .13 * h) * .97 + .015; }
