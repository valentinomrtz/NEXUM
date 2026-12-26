// Hue wheel in OKLab: brightness stays, so nothing goes dim on the wall. 1.0 = almost all the way round.
#include "fx/common.glsl"
void main() { o = vec4(hueRotate(S(v_uv), u_amt * TAU * .92), 1.); }
