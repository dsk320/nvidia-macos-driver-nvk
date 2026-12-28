# Adapted from HighDelay tools/test_fcwarm.py
import hashlib
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

lib, ll, sets_file = sys.argv[1:4]
root = pathlib.Path(sys.argv[4] if len(sys.argv) > 4 else pathlib.Path(__file__).resolve().parents[1])
src = (root / "plugin/NVMTLLibraryLoad.m").read_text()
fails = 0


def arm(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f" ({str(detail).strip()[-500:]})"))


def cut(start, end):
    i = src.index(start)
    return src[i:src.index(end, i)]


# The pieces in source order. The spec-constant pointers stay NULL here (the one-module path is off unless NVMTL_FC_SPEC=1),
# and the cache file reader/writer moved out of the fc block when the framed format came in, so both are cut too.
parts = [
    cut("typedef int (*nvmtl_spec_fn)", "static nvmtl_spec_apply_fn xlate_spec_apply;") + "static nvmtl_spec_apply_fn xlate_spec_apply;\n",
    cut("static _Atomic unsigned long gSpvHit, gSpvMiss, gSpvStored;", "static _Atomic unsigned long long gSpvAdded;"),
    cut("@interface NVMTLAirDigest : NSObject", "static BOOL nvmtl_air_unroll_wanted(NSData *air);"),
    cut("static _Atomic unsigned long gCacheRefused, gCacheSkippedLost;", "// ---- one translation per module (nvmtl_pretranslate.h) ----"),
    cut("static __thread int g_fc_expect_link;", "static int nvmtl_reflect_air("),
]
HARNESS = r'''
#import <Foundation/Foundation.h>
#include <CommonCrypto/CommonDigest.h>
#include <dlfcn.h>
#include <libproc.h>
#include <errno.h>
#include <fcntl.h>
#include <objc/runtime.h>
#include <os/lock.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <dirent.h>
#include <stdatomic.h>
#include <time.h>
#include <unistd.h>
#define nvlog(...) (fprintf(stderr, __VA_ARGS__), fputc('\n', stderr))
typedef int (*nvmtl_fc_fn)(const char *ll, const char *stage, const uint32_t *idx, const uint32_t *sizes,
                           const uint8_t *const *payloads, size_t n, uint8_t **out, size_t *out_len, char *err, size_t err_len);
typedef void (*nvmtl_free_fn)(uint8_t *p, size_t len);
static nvmtl_fc_fn xlate_fc;
static nvmtl_free_fn xlate_free;
static int nvmtl_xlate_ready(void) { return xlate_fc != NULL; }
static char gXlateTag[80] = "testbuild";
// the cache folder and file names: the plugin's naming, in a folder the test chooses
static NSString *nvmtl_spvcache_dir(void) { return @(getenv("TEST_CACHE")); }
static NSString *nvmtl_spvcache_path_digest(const unsigned char h[CC_SHA256_DIGEST_LENGTH], NSString *stage) {
    char hex[2 * CC_SHA256_DIGEST_LENGTH + 1];
    for (int i = 0; i < CC_SHA256_DIGEST_LENGTH; i++) snprintf(hex + 2 * i, 3, "%02x", h[i]);
    return [nvmtl_spvcache_dir() stringByAppendingPathComponent:[NSString stringWithFormat:@"%s.%@.%s.c3.spv", hex, stage, gXlateTag]];
}
BOOL nvmtl_needs_visible_link(NSString *air, NSString *why) { (void)air; (void)why; return NO; }
int nvmtl_vk_lost(void) { return 0; }   // no GPU here: the cache writer's lost-device skip never fires
''' + f'#include "{root}/plugin/nvmtl_cache_file.h"\n' + r'''
// declared in NVMTLObjects.m in the plugin's single translation unit
enum { NVMTL_AIRF_KNOWN = 1, NVMTL_AIRF_DYLD_TABLE = 2, NVMTL_AIRF_ISECT_TABLE = 4 };
''' + "\n".join(parts) + r'''
static NSArray *test_sets(const char *file) {
    NSMutableArray *out = [NSMutableArray array];
    for (NSString *line in [[NSString stringWithContentsOfFile:@(file) encoding:NSUTF8StringEncoding error:NULL] componentsSeparatedByString:@"\n"]) {
        if (!line.length) continue;
        NSMutableDictionary *d = [NSMutableDictionary dictionary];
        for (NSString *kv in [line componentsSeparatedByString:@","]) {
            NSArray *p = [kv componentsSeparatedByString:@":"];
            NSMutableArray *b = [NSMutableArray array];
            NSString *h = p[1];
            for (NSUInteger i = 0; i + 1 < h.length + 1 && i < h.length; i += 2)
                [b addObject:@((uint8_t)strtoul([h substringWithRange:NSMakeRange(i, 2)].UTF8String, NULL, 16))];
            d[p[0]] = b;
        }
        [out addObject:d];
    }
    return out;
}
// what the plugin's newFunctionWithName:constantValues: hands over: the dictionary plus packed index/size/payload arrays
static NSData *test_live(NSString *ll, NSDictionary *c, double *ms) {
    size_t n = c.count, k = 0;
    uint32_t idx[256], sz[256]; const uint8_t *pay[256]; uint8_t bytes[256][16];
    for (NSString *key in c) {
        NSArray *a = c[key]; idx[k] = (uint32_t)key.integerValue; sz[k] = (uint32_t)a.count;
        for (NSUInteger j = 0; j < a.count; j++) bytes[k][j] = [a[j] unsignedCharValue];
        pay[k] = bytes[k]; k++;
    }
    NSString *e = nil;
    uint64_t t0 = clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW);
    NSData *d = nvmtl_translate_with_fc_cached(ll, @"fragment", @"fixed_frag_lpf_cpf", c, idx, sz, pay, n, &e);
    if (ms) *ms = (clock_gettime_nsec_np(CLOCK_MONOTONIC_RAW) - t0) / 1e6;
    if (!d) fprintf(stderr, "translate failed: %s\n", e.UTF8String);
    return d;
}
static void test_wait_warm(void) {
    for (int i = 0; i < 1200; i++) {
        os_unfair_lock_lock(&gFcWarmLock);
        const NSUInteger busy = gFcWarmInFlight.count;
        os_unfair_lock_unlock(&gFcWarmLock);
        if (!busy) break;
        usleep(100000);
    }
    nvmtl_cache_io_drain();
}
int main(int argc, char **argv) {
    @autoreleasepool {
        void *h = dlopen(getenv("TEST_LIB"), RTLD_NOW);
        if (!h) { fprintf(stderr, "dlopen: %s\n", dlerror()); return 2; }
        xlate_fc = (nvmtl_fc_fn)dlsym(h, "nvmtl_translate_fc"); xlate_free = (nvmtl_free_fn)dlsym(h, "nvmtl_translate_free");
        NSString *ll = [NSString stringWithContentsOfFile:@(getenv("TEST_LL")) encoding:NSUTF8StringEncoding error:NULL];
        NSArray *sets = test_sets(getenv("TEST_SETS"));
        // argv: a list of set numbers to ask for, in order; "w" waits for the warm-up to finish
        for (int i = 1; i < argc; i++) {
            if (!strcmp(argv[i], "w")) { test_wait_warm(); continue; }
            double ms = 0; NSData *d = test_live(ll, sets[(NSUInteger)atoi(argv[i])], &ms);
            printf("ASKED %s %lu B %.0f ms\n", argv[i], (unsigned long)d.length, ms);
        }
        test_wait_warm();
    }
    return 0;
}
'''

work = pathlib.Path(tempfile.mkdtemp(prefix="fcwarm-"))
(work / "t.m").write_text(HARNESS)
cc = subprocess.run(["clang", "-fobjc-arc", "-O1", "-w", "-framework", "Foundation", str(work / "t.m"), "-o", str(work / "t")],
                    capture_output=True, text=True)
arm("the production warm-up and cache code compile out of NVMTLLibraryLoad.m", cc.returncode == 0, cc.stderr)
if cc.returncode: print(cc.stderr[:1500])
if cc.returncode:
    sys.exit(1)


def boot(cache, asks, extra=None):
    env = dict(os.environ, TEST_LIB=lib, TEST_LL=ll, TEST_SETS=sets_file, TEST_CACHE=str(cache), **(extra or {}))
    t = time.time()
    p = subprocess.run([str(work / "t"), *asks], capture_output=True, text=True, env=env, timeout=900)
    return p, time.time() - t


def files(cache):
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in pathlib.Path(cache).glob("*.c3.spv")}


# The production digest and framed cache writer stay intact. Feed only slow recorded variants of this AIR.
import base64,json,struct
air=pathlib.Path(ll).read_bytes()
digest=hashlib.sha256(struct.pack('<Q',len(air))+air).hexdigest()
rows=[line for line in pathlib.Path(sets_file).read_text().splitlines() if line.startswith(digest+' ')]
cfgs=[json.loads(base64.b64decode(line.split()[1])) for line in rows]
assert len(cfgs)>=15 and all(c['stage']=='fragment' and c['entry']=='fixed_frag_lpf_cpf' for c in cfgs)
sets_file=str(work/'sets')
pathlib.Path(sets_file).write_text(''.join(','.join(k+':'+bytes(b).hex() for k,b in c['constants'].items())+'\n' for c in cfgs))
cache=work/'private'
cache.mkdir()
(cache/'.fcwarm.v1').write_text(''.join(row+'\n' for row in rows))
burst = bool(os.getenv('RC6_BURST'))
print(f'Replaying {len(cfgs)} real fixed_frag_lpf_cpf sets from one {len(air)} B AIR module. Drain between requests: {not burst}.',flush=True)
asks=[str(n) for n in range(len(cfgs))] if burst else [k for n in range(len(cfgs)) for k in (str(n),'w')]
p,wall=boot(cache,asks)
if p.returncode: print('error',p.returncode,p.stderr[-700:]); sys.exit(1)
ms=[int(row.split()[4]) for row in p.stdout.splitlines() if row.startswith('ASKED ')]
count=len(cfgs)
miss=p.stderr.count("fc cache: miss ")
hits=p.stderr.count("fc cache: HIT ")
assert len(ms)==count and miss+hits==count,(miss,hits,p.stderr[-500:])
blobs=files(cache)
assert len(blobs)==count,(len(blobs),count,p.stderr[-500:])
signature=hashlib.sha256(json.dumps(blobs,sort_keys=True).encode()).hexdigest()
print(f'live miss {miss}, warm hit {hits}, total live ms {sum(ms)}, wall (including drain) {wall:.2f} s. Framed output signature {signature}',flush=True)
p,wall=boot(cache,[str(n) for n in reversed(range(count))])
assert not p.returncode and p.stderr.count("fc cache: HIT ")==count and files(cache)==blobs
print(f'PASS replay hits {count}/{count} without translation after relaunch.')
shutil.rmtree(work)
