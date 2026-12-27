flat in vec3 v_col; flat in vec4 v_shape; out vec4 o;
void main() {
    #ifndef SHADOW
    vec2 q = vec2(gl_PointCoord.x, 1. - gl_PointCoord.y) * 2. - 1.;
    #ifdef SPARK
    float k = exp(-dot(q, q) * 5.) - .007; o = vec4(v_col * max(k, 0.), 0.); return;
    #endif
    if (v_shape.w > .5 && v_shape.w < 1.5) {                     // capsule along the motion
        float t = dot(q, v_shape.xy), w = v_shape.z;
        vec2 d = q - v_shape.xy * clamp(t, w - 1., 1. - w);
        if (dot(d, d) > w * w) discard;
    } else if (v_shape.w < .5) {                                 // disc facing its normal
        float z = dot(q, v_shape.xy) / v_shape.z;
        if (dot(q, q) + z * z > 1.) discard;
    }
    o = vec4(v_col, 1.);
    #else
    o = vec4(0);
    #endif
}
