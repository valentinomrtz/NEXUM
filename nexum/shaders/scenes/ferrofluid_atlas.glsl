// The spike field lives in a cube map unrolled to a 3x2 atlas (with a gutter so
// bilinear filtering never crosses a face). Texel = (sum of exp(K h_i), sum of exp(K h_i) grad h_i):
// a smooth union of all spikes, with its exact gradient.
#define FIELD_K 11.
#define GUTTER 1.04
const vec3 FN[3] = vec3[3](vec3(1, 0, 0), vec3(0, 1, 0), vec3(0, 0, 1));
