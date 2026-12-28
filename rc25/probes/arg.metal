#include <metal_stdlib>
using namespace metal;
struct Params { constant uint *size [[id(0)]]; };
struct Environment { thread texture2d<float>* image; thread sampler *filter; };
struct Inputs { Environment env; };
__attribute__((noinline)) static float4 viaHelper(thread const Inputs& fields, float2 pos, constant Params &params) {
    float k = 1.0f / float(*params.size);
    float4 v = float4(0);
    for (uint i=0; i<6; ++i) {
        float2 coord = float2(fract((pos.x + float(i)) * k), 0.5f);
        v += fields.env.image->sample(*fields.env.filter, coord, gradient2d(float2(k,0),float2(0,k)));
    }
    return v*(1.0f/6.0f);
}
vertex float4 vs(uint i [[vertex_id]]) {
    return float4(i==1?3.0f:-1.0f, i==2?3.0f:-1.0f, 0.0f, 1.0f);
}
fragment float4 fs(float4 pos [[position]], texture2d<float> image [[texture(0)]], sampler filter [[sampler(0)]], constant Params& params [[buffer(0)]]) {
    Inputs inputs = {{&image, &filter}};
    return viaHelper(inputs, pos.xy, params);
}
