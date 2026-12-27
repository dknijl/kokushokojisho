// Render review thumbnails only. Original pixels and evidence never come from this cache.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <CommonCrypto/CommonDigest.h>
#include <turbojpeg.h>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <thread>
#include <vector>

namespace {
constexpr int width = 256, height = 352, pixels = width * height;
struct Crop { int x, y, w, h; };
using Clock = std::chrono::steady_clock;
using Bytes = unsigned char;
std::atomic<long long> cpuNs{0}, gpuNs{0};

const char *shader = R"metal(
#include <metal_stdlib>
using namespace metal;
kernel void preview(device const uchar4 *src [[buffer(0)]],
                    device uchar4 *dest [[buffer(1)]],
                    constant int4 *crops [[buffer(2)]],
                    constant int4 &size [[buffer(3)]],
                    uint3 tid [[thread_position_in_grid]]) {
    int4 r = crops[tid.z];
    int2 p = int2(tid.xy);
    uint4 sum = 0;
    for (int j=1; j<4; j+=2) for (int i=1; i<4; i+=2) {
        int2 xy = r.xy + ((4*p+int2(i,j))*r.zw)/(4*size.zw);
        sum += any(xy<0) || any(xy>=size.xy) ? uint4(246,245,237,255) :
               uint4(src[xy.y*size.x+xy.x]);
    }
    dest[(tid.z*size.w+tid.y)*size.z+tid.x] = uchar4((sum+2)/4);
}
)metal";

void cpu(const Bytes *src, Bytes *out, int w, int h, const std::vector<Crop>& crops) {
    const Bytes paper[4] = {246,245,237,255};
    for (const auto& r: crops)
        for (int y=0; y<height; ++y) for (int x=0; x<width; ++x) {
            int sum[4] = {2,2,2,2};
            for (int j: {1,3}) for (int i: {1,3}) {
                int u=r.x+(4*x+i)*r.w/(4*width), v=r.y+(4*y+j)*r.h/(4*height);
                const Bytes *p = (u<0 || v<0 || u>=w || v>=h) ? paper : src+4*(v*w+u);
                for (int c=0;c<4;++c) sum[c]+=p[c];
            }
            for (int c: sum) *out++=c/4;
        }
}

struct Metal {
    id<MTLDevice> device;
    id<MTLCommandQueue> queue;
    id<MTLComputePipelineState> pipeline;
    void setup() {
        device=MTLCreateSystemDefaultDevice();
        if (!device) throw std::runtime_error("No Metal device available");
        NSError *error=nil;
        auto library=[device newLibraryWithSource:[NSString stringWithUTF8String:shader] options:nil error:&error];
        if (!library) throw std::runtime_error(error.localizedDescription.UTF8String);
        pipeline=[device newComputePipelineStateWithFunction:[library newFunctionWithName:@"preview"] error:&error];
        if (!pipeline) throw std::runtime_error(error.localizedDescription.UTF8String);
        queue=[device newCommandQueue];
        if (!queue) throw std::runtime_error("Cannot allocate Metal queue");
        fprintf(stderr,"Metal: %s\n",device.name.UTF8String);
    }

    void draw(id<MTLBuffer> src,id<MTLBuffer> dst,int w,int h,const std::vector<Crop>& crops) {
        int sizes[]={w,h,width,height};
        auto cmd=[queue commandBuffer];
        auto enc=[cmd computeCommandEncoder];
        [enc setComputePipelineState:pipeline];
        [enc setBuffer:src offset:0 atIndex:0];
        [enc setBuffer:dst offset:0 atIndex:1];
        [enc setBytes:crops.data() length:sizeof(Crop)*crops.size() atIndex:2];
        [enc setBytes:sizes length:sizeof(sizes) atIndex:3];
        [enc dispatchThreads:MTLSizeMake(width,height,crops.size()) threadsPerThreadgroup:MTLSizeMake(16,16,1)];
        [enc endEncoding];
        [cmd commit];
        [cmd waitUntilCompleted];
        if (cmd.status!=MTLCommandBufferStatusCompleted) throw std::runtime_error("Metal rendering failed");
        gpuNs.fetch_add((long long)((cmd.GPUEndTime-cmd.GPUStartTime)*1e9));
    }
};

struct Codec {
    tjhandle handle;
    explicit Codec(int type):handle(tj3Init(type)) {
        if (!handle) throw std::runtime_error("JPEG codec unavailable");
    }
    ~Codec(){tj3Destroy(handle);}
    void check(int result){if(result<0)throw std::runtime_error(tj3GetErrorStr(handle));}
};

void page(NSDictionary *job,Metal& metal,bool compare) {
    NSData *jpeg=[NSData dataWithContentsOfFile:job[@"source"] options:NSDataReadingMappedIfSafe error:nil];
    if (!jpeg || jpeg.length>UINT32_MAX) throw std::runtime_error("Invalid JPEG source");
    Bytes hash[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256(jpeg.bytes,(CC_LONG)jpeg.length,hash);
    char hex[65];
    for (int i=0;i<32;i++) snprintf(hex+2*i,3,"%02x",hash[i]);
    if (![job[@"sha"] isEqualToString:[NSString stringWithUTF8String:hex]])
        throw std::runtime_error("Scan changed during build");
    Codec decoder(TJINIT_DECOMPRESS), encoder(TJINIT_COMPRESS);
    const auto *data=static_cast<const Bytes*>(jpeg.bytes);
    decoder.check(tj3DecompressHeader(decoder.handle,data,jpeg.length));
    int w=tj3Get(decoder.handle,TJPARAM_JPEGWIDTH),h=tj3Get(decoder.handle,TJPARAM_JPEGHEIGHT);
    if (w<=0 || h<=0 || w>16384 || h>16384 || w!=[job[@"w"] intValue] || h!=[job[@"h"] intValue])
        throw std::runtime_error("Unexpected scan dimensions");
    NSArray *tiles=job[@"tiles"];
    if (!tiles.count || tiles.count>240) throw std::runtime_error("Invalid batch size");
    std::vector<Crop> crops;
    for (NSDictionary *tile in tiles) {
        NSArray *r=tile[@"rect"];
        Crop crop{[r[0] intValue],[r[1] intValue],[r[2] intValue],[r[3] intValue]};
        if (crop.w<1 || crop.h<1 || crop.w>65536 || crop.h>65536 ||
            crop.x < -65536 || crop.y < -65536 || crop.x>=w || crop.y>=h)
            throw std::runtime_error("Invalid crop");
        crops.push_back(crop);
    }
    const size_t inSize=4ull*w*h, outSize=4ull*pixels*tiles.count;
    id<MTLBuffer> src=[metal.device newBufferWithLength:inSize options:MTLResourceStorageModeShared];
    id<MTLBuffer> dst=[metal.device newBufferWithLength:outSize options:MTLResourceStorageModeShared];
    if (metal.device && (!src || !dst)) throw std::runtime_error("GPU memory allocation failed");
    std::vector<Bytes> input(src?0:inSize), reference(!dst||compare?outSize:0);
    auto *raw=src?static_cast<Bytes*>(src.contents):input.data();
    auto *out=dst?static_cast<Bytes*>(dst.contents):reference.data();
    decoder.check(tj3Decompress8(decoder.handle,data,jpeg.length,raw,0,TJPF_RGBA));
    if (dst) metal.draw(src,dst,w,h,crops);
    if (!dst || compare) {
        auto start=Clock::now();
        cpu(raw,reference.data(),w,h,crops);
        cpuNs.fetch_add(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count());
        if (compare && memcmp(out,reference.data(),outSize)) throw std::runtime_error("CPU/Metal pixels differ");
    }
    encoder.check(tj3Set(encoder.handle,TJPARAM_QUALITY,91));
    encoder.check(tj3Set(encoder.handle,TJPARAM_SUBSAMP,TJSAMP_444));
    for (NSUInteger i=0;i<tiles.count;++i) {
        Bytes *buf=nullptr;
        size_t size=0;
        int result=tj3Compress8(encoder.handle,out+4*pixels*i,width,0,height,TJPF_RGBA,&buf,&size);
        bool ok=result==0 && [[NSData dataWithBytesNoCopy:buf length:size freeWhenDone:NO]
                                writeToFile:tiles[i][@"output"] atomically:YES];
        tj3Free(buf);
        if (!ok) throw std::runtime_error("JPEG write failed");
    }
}
}

int main(int argc,char **argv) {
    @autoreleasepool {
        if (argc!=2 || (strcmp(argv[1],"cpu") && strcmp(argv[1],"metal") && strcmp(argv[1],"compare"))) return 2;
        NSArray *jobs=[NSJSONSerialization JSONObjectWithData:[[NSFileHandle fileHandleWithStandardInput] readDataToEndOfFile]
                                                      options:0 error:nil];
        if (![jobs isKindOfClass:[NSArray class]]) return 2;
        Metal metal{};
        try {if (strcmp(argv[1],"cpu")) metal.setup();}
        catch(const std::exception& e){fprintf(stderr,"%s\n",e.what());return 1;}
        std::atomic<size_t> cursor{0};
        std::atomic<bool> failed{false};
        std::vector<std::thread> pool;
        for (unsigned i=0;i<4;i++) pool.emplace_back([&]{
            while (!failed.load()) @autoreleasepool {
                size_t index=cursor.fetch_add(1);
                if(index>=jobs.count)break;
                try {page(jobs[index],metal,!strcmp(argv[1],"compare"));}
                catch(const std::exception& e){failed=true;fprintf(stderr,"page %zu: %s\n",index,e.what());}
            }
        });
        for(auto& thread:pool)thread.join();
        fprintf(stderr,"pages=%lu summed_cpu_ms=%.3f summed_kernel_ms=%.3f\n",
                (unsigned long)jobs.count,cpuNs.load()/1e6,gpuNs.load()/1e6);
        return failed?1:0;
    }
}
