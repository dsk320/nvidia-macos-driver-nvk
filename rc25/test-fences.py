import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

if os.geteuid() == 0 or sys.platform != "darwin" or not __debug__:
    sys.exit("Run on macOS with a regular account and Python assertions enabled.")

plugin = Path(__file__).resolve().parents[1] / "plugin"
events = (plugin / "NVMTLEventSync.m").read_text()
vulkan = (plugin / "nvmtl_vk.c").read_text()


def function(text, signature):
    start = text.index(signature)
    return text[start:text.index("\n}", start) + 2] + "\n"


finish = function(vulkan, "static int nvmtl_vk_finish_notifying(")
order = [
    "wr = pvkWaitForFences",
    "if (wr != VK_SUCCESS || g_state != 1)",
    "return -2;",
    "if (c->fx_seq) {",
    "pthread_mutex_lock(&g_grace_lock);",
    "__atomic_store_n(&g_cmd_finished_seq, c->fx_seq, __ATOMIC_RELEASE);",
    "pthread_mutex_unlock(&g_grace_lock);",
    "if (ready) ready();",
    "nvmtl_image_grace_reap();",
    "nvmtl_cmd_retire(c);",
    "return 0;",
]
positions = [finish.index(item) for item in order]
assert positions == sorted(positions) and finish.count("ready();") == 1
assert "nvmtl_vk_finish_notifying(f, trace, nil)" in vulkan
assert "nvmtl_vk_finish_notifying(f, NULL, ready)" in vulkan
publish = function(events, "static BOOL nvmtl_ws_publish_single(")
expected = "f7a56518917e64a1f6d138957d3a6fa1393eb22f8bc3660ba24328564af06886"
assert hashlib.sha256(publish.encode()).hexdigest() == expected, "Review changes to the locked publication checks"
print("PASS fence success, watermark, unlock, notification, reclamation and holder checks", flush=True)

fixture = r"""
#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#include <assert.h>
#include <stdatomic.h>

typedef struct { int seq, status; } nvmtl_inflight;
static int phase, marks, frees, markAt, race, nout, ndirty;
static _Atomic unsigned gsub_inflight;
static BOOL result, ws, trace, ws_enabled;

@interface NVMTLCommandBuffer : NSObject { @public NSArray *_parts; }
@end
@implementation NVMTLCommandBuffer
@end
@interface NVMTLSubmissionPart : NSObject {
@public
    nvmtl_inflight *inflight;
    BOOL queueSubmitted, surfaceCopyRecorded;
    NSSet *surfaces;
}
@end
@implementation NVMTLSubmissionPart
@end
@interface NVMTLTexture : NSObject {
@public
    BOOL _parent, _vramOn;
    unsigned _surf;
    struct { int img; } _surfaceLinear;
}
- (BOOL)nvmtlSurfaceOut;
- (BOOL)nvmtlSurfaceOutDirtied:(BOOL)dirty;
@end
@implementation NVMTLTexture
- (BOOL)nvmtlSurfaceOut { nout++; return result; }
- (BOOL)nvmtlSurfaceOutDirtied:(BOOL)dirty { assert(dirty); ndirty++; return result; }
@end
@interface NVMTLSurfaceHolds : NSObject {
@public
    BOOL early;
    NSSet *writerMembers, *writerGroups, *dirtied;
    NSMutableSet *ids;
    unsigned singleID;
    NVMTLTexture *singleDirty;
}
@end
@implementation NVMTLSurfaceHolds
@end
static BOOL nvmtl_ws_is_windowserver(void) { return ws; }
static BOOL nvmtl_frame_trace_enabled(void) { return trace; }
static BOOL nvmtl_ws_single_surface_on(void) { return ws_enabled; }
static unsigned IOSurfaceGetID(unsigned s) { return s; }
static const void *nvmtl_ws_marks_key = &nvmtl_ws_marks_key;
static NSCountedSet *nvmtl_ws_pending_holds;
static NSDictionary *nvmtl_ws_deferred, *nvmtl_ws_writer_groups;
static id nvmtl_ws_lock(void) { return nvmtl_ws_pending_holds; }
static void nvmtl_ws_mark(unsigned sid, BOOL mark) {
    assert(sid == 1 && !mark && phase >= 1);
    marks++;
    markAt = phase;
}
static int nvmtl_vk_notify_surface(nvmtl_inflight *f, __attribute__((noescape)) dispatch_block_t ready) {
    assert(phase == 0 && atomic_load(&gsub_inflight) == 1);
    if (f->status) return f->status;
    if (race == 1) [nvmtl_ws_pending_holds addObject:@1];
    if (race == 2) nvmtl_ws_deferred = @{@1:@1};
    if (race == 3) nvmtl_ws_writer_groups = @{@1:@1};
    phase = 1;
    if (f->seq && ready) ready();
    assert(frees == 0);
    phase = 2;
    return 0;
}
static int nvmtl_vk_submit_finish(nvmtl_inflight *f) { return nvmtl_vk_notify_surface(f, nil); }
static void nvmtl_vk_inflight_free(nvmtl_inflight *f) {
    assert(phase == 2 && f && gsub_inflight == 0);
    frees++;
}
"""
fixture += function(events, "static int nvmtl_gsub_finish_notifying(")
fixture += function(events, "static int nvmtl_gsub_finish(")
fixture += publish
fixture += function(events, "typedef struct { BOOL handled, published; } NVMTLFencePublication;")
fixture += r"""
static void trial(int i, BOOL ok) {
    NVMTLCommandBuffer *c = [NVMTLCommandBuffer new];
    NVMTLSubmissionPart *p = [NVMTLSubmissionPart new];
    NVMTLTexture *t = [NVMTLTexture new];
    t->_surf = i == 6 ? 0 : 1;
    t->_vramOn = i != 7;
    t->_parent = i == 8;
    t->_surfaceLinear.img = i == 9;
    c->_parts = i == 2 ? @[p,p] : @[p];
    p->queueSubmitted = i != 3;
    p->surfaceCopyRecorded = i == 4;
    p->surfaces = i == 5 ? [NSSet setWithObjects:t, [NVMTLTexture new], nil] : [NSSet setWithObject:t];
    ws = i != 10;
    trace = i == 11;
    ws_enabled = ws && i != 12;
    NVMTLSurfaceHolds *h = [NVMTLSurfaceHolds new];
    h->early = i != 13;
    h->singleID = i == 14 ? 2 : 1;
    h->singleDirty = i == 15 ? nil : t;
    if (i == 16) h->writerMembers = [NSSet set];
    if (i == 17) h->writerGroups = [NSSet set];
    nvmtl_ws_pending_holds = [[NSCountedSet alloc] initWithArray:@[@1]];
    nvmtl_ws_deferred = nvmtl_ws_writer_groups = nil;
    if (i != 18) objc_setAssociatedObject(c, nvmtl_ws_marks_key, h, OBJC_ASSOCIATION_RETAIN_NONATOMIC);
    int status = i == 19 ? -2 : i == 20 ? -1 : 0;
    nvmtl_inflight infl = {.seq = i != 21, .status = status};
    p->inflight = &infl;
    phase = frees = marks = markAt = nout = ndirty = 0;
    gsub_inflight = 1;
    result = ok;
    NVMTLFencePublication atFence = {0};
    int r = nvmtl_ws_finish_part(c, i == 1, p, &atFence);
    assert(r == status && !p->inflight && !gsub_inflight && frees == !status);
    BOOL allowed = (!i || i == 22) && !race;
    assert(atFence.handled == allowed && marks == allowed && ndirty == allowed && !nout);
    if (allowed) assert(markAt == 1 && atFence.published == ok && !h->singleID && !nvmtl_ws_pending_holds.count);
    else assert(h->singleID && nvmtl_ws_pending_holds.count);
    BOOL published = r == 0;
    if (published) {
        if (atFence.handled) published = atFence.published;
        else (void)nvmtl_ws_publish_single(c, i == 1, p, &published);
    }
    if (allowed || (!race && i == 21))
        assert(marks == 1 && ndirty == 1 && published == ok && markAt == (i == 21 ? 2 : 1));
    if (r || race) assert(!marks && !nout && !ndirty);
}
int main(void) {
    unsigned trials = 0;
    for (int rep = 0; rep < 32; rep++)
        for (int i = 0; i <= 22; i++)
            for (race = 0; race < 4; race++)
                for (int ok = 0; ok < 2; ok++) @autoreleasepool {
                    trial(i, ok);
                    ++trials;
                }
    assert(trials == 5888);
    printf("PASS %u trials including competing writers, deferrals, groups, missing sequence, failures and one-time publication\n", trials);
    return 0;
}
"""

with tempfile.TemporaryDirectory(prefix="rc25-fences-") as folder:
    tmp = Path(folder).resolve()
    env = dict(PATH="/usr/bin:/bin:/usr/sbin:/sbin", HOME=str(tmp), TMPDIR=str(tmp) + "/",
               CLANG_MODULE_CACHE_PATH=str(tmp / "modules"))
    if os.environ.get("DEVELOPER_DIR"):
        env["DEVELOPER_DIR"] = os.environ["DEVELOPER_DIR"]
    (tmp / "fence.m").write_text(fixture)
    for label, flags in [("ordinary", []), ("ASan and UBSan", ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"])]:
        print("Running", label, flush=True)
        subprocess.run(["xcrun", "clang", "-O1", "-fobjc-arc", "-Wall", "-Werror", *flags,
                        "fence.m", "-framework", "Foundation", "-o", "fence"],
                       cwd=tmp, env=env, check=True, timeout=90)
        subprocess.run(["./fence"], cwd=tmp, env=env, check=True, timeout=25)
