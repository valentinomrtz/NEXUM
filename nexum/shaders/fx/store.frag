// Copy into the packed (R11G11B10F) frame store, dithered so gradients don't band.
#include "fx/common.glsl"
void main() { o = vec4(clean(S(v_uv)) * (1. + (dither(gl_FragCoord.xy) - .5) / 48.), 1.); }
