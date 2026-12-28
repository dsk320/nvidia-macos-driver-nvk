#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#import <IOKit/IOKitLib.h>
#import <objc/runtime.h>
#include <dlfcn.h>
#include <unistd.h>
#include <stdlib.h>
#include <stdio.h>
#include <limits.h>
#include <string.h>
@interface NSObject (ProbeDevice)
- (instancetype)initWithAcceleratorPort:(mach_port_t)port;
@end
#define CHECK(x) do { if (!(x)){fprintf(stderr,"check failed %d %s\n",__LINE__,#x); exit(2);} } while(0)
enum {W=32,H=8};
int main(int argc,char**argv){ @autoreleasepool{
  alarm(45);
  CHECK(argc==3);
  void *mod=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL); if(!mod)fprintf(stderr,"%s\n",dlerror()); CHECK(mod);
  io_service_t port=IOServiceGetMatchingService(kIOMainPortDefault,IOServiceMatching("NVAccel")); CHECK(port);
  id<MTLDevice> d=[[NSClassFromString(@"NVMTLDevice")alloc]initWithAcceleratorPort:port];IOObjectRelease(port);CHECK(d);
  char a[PATH_MAX],b[PATH_MAX];CHECK(realpath(argv[1],a)&&realpath(class_getImageName([d class]),b)&&!strcmp(a,b));
  printf("direct plugin verified, GPU %s\n",d.name.UTF8String);
  NSError *err=nil;
  id<MTLLibrary> l=[d newLibraryWithURL:[NSURL fileURLWithPath:@(argv[2])] error:&err]; if(err) NSLog(@"%@",err);CHECK(l);
  MTLRenderPipelineDescriptor *p=[MTLRenderPipelineDescriptor new];p.vertexFunction=[l newFunctionWithName:@"vs"];p.fragmentFunction=[l newFunctionWithName:@"fs"];
  CHECK(p.vertexFunction&&p.fragmentFunction);
  p.colorAttachments[0].pixelFormat=MTLPixelFormatRGBA8Unorm;
  id<MTLRenderPipelineState> state=[d newRenderPipelineStateWithDescriptor:p error:&err]; if(!state)NSLog(@"%@",err); CHECK(state);
  if(getenv("PIPELINE_ONLY")){printf("PASS argument table with indirect width and texture sampling pipeline\n");return 0;}
  id<MTLCommandQueue> q=[d newCommandQueue];CHECK(q);
  MTLTextureDescriptor *td=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatRGBA8Unorm width:W height:H mipmapped:NO];
  td.storageMode=MTLStorageModeManaged;td.usage=MTLTextureUsageShaderRead;
  id<MTLTexture> input=[d newTextureWithDescriptor:td];CHECK(input);
  td.usage=MTLTextureUsageRenderTarget;
  id<MTLTexture> output=[d newTextureWithDescriptor:td];CHECK(output);
  MTLSamplerDescriptor *sd=[MTLSamplerDescriptor new];
  sd.minFilter=MTLSamplerMinMagFilterNearest;sd.magFilter=MTLSamplerMinMagFilterNearest;
  id<MTLSamplerState> sampler=[d newSamplerStateWithDescriptor:sd];CHECK(sampler);
  unsigned bad=0,count=0,maxErr=0; uint32_t w=W;
  BOOL viaTable=[[@(argv[2]) lastPathComponent] isEqualToString:@"arg.metallib"];
  id<MTLBuffer> table=nil, widthBuffer=nil;
  if(viaTable){
    id<MTLArgumentEncoder> ae=[p.fragmentFunction newArgumentEncoderWithBufferIndex:0];
    CHECK(ae&&ae.encodedLength>=8&&ae.encodedLength<=4096);
    table=[d newBufferWithLength:MAX(256,ae.encodedLength) options:MTLResourceStorageModeShared];
    widthBuffer=[d newBufferWithLength:256 options:MTLResourceStorageModeShared];
    CHECK(table&&widthBuffer&&widthBuffer.contents&&table.contents);
    memcpy(widthBuffer.contents,&w,sizeof w);
    [ae setArgumentBuffer:table offset:0];
    [ae setBuffer:widthBuffer offset:0 atIndex:0];
    uint64_t written=0;memcpy(&written,table.contents,sizeof written);
    CHECK(written && written==widthBuffer.gpuAddress);
    printf("indirect table and device address checked\n");
  }
  for(int round=0;round<8;++round) @autoreleasepool{
    uint8_t src[H][W][4],dst[H][W][4]={0};
    for(int y=0;y<H;y++) for(int x=0;x<W;x++) for(int k=0;k<4;k++)
      src[y][x][k]=(k==3)?255:6*((x*(3+k*5)+k*7+round*17)%42);
    [input replaceRegion:MTLRegionMake2D(0,0,W,H) mipmapLevel:0 withBytes:src bytesPerRow:4*W];
    MTLRenderPassDescriptor *rp=[MTLRenderPassDescriptor renderPassDescriptor];
    rp.colorAttachments[0].texture=output;rp.colorAttachments[0].loadAction=MTLLoadActionClear;rp.colorAttachments[0].storeAction=MTLStoreActionStore;
    id<MTLCommandBuffer> cb=[q commandBuffer];
    id<MTLRenderCommandEncoder> enc=[cb renderCommandEncoderWithDescriptor:rp]; CHECK(enc);
    [enc setRenderPipelineState:state];[enc setFragmentSamplerState:sampler atIndex:0];[enc setFragmentTexture:input atIndex:0];
    if(viaTable) {
      [enc useResource:widthBuffer usage:MTLResourceUsageRead stages:MTLRenderStageFragment];
      [enc setFragmentBuffer:table offset:0 atIndex:0];
    } else { [enc setFragmentBytes:&w length:sizeof(w) atIndex:0]; }
    [enc drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];[enc endEncoding];
    id<MTLBlitCommandEncoder> blit=[cb blitCommandEncoder];[blit synchronizeResource:output];[blit endEncoding];
    [cb commit];[cb waitUntilCompleted];if(cb.error)NSLog(@"%@",cb.error);CHECK(cb.status==MTLCommandBufferStatusCompleted&&!cb.error);
    [output getBytes:dst bytesPerRow:4*W fromRegion:MTLRegionMake2D(0,0,W,H) mipmapLevel:0];
    for(int y=0;y<H;y++) for(int x=0;x<W;x++) for(int k=0;k<4;k++){
      unsigned sum=0;for(int i=0;i<6;i++)sum+=src[y][(x+i)%W][k];
      int expected=sum/6;unsigned dif=abs((int)dst[y][x][k]-expected);count++;
      if(dif>maxErr)maxErr=dif;
      if(dif&&bad++<3)fprintf(stderr,"pixel(%d,%d) ch=%d got %d want %d\n",x,y,k,dst[y][x][k],expected);
    }
  }
  printf("rendered=8 pixels=%d channels=%u mismatched=%u maxErr=%u %s\n",8*W*H,count,bad,maxErr,bad?"FAIL":"PASS");
  return bad?3:0;
}}
