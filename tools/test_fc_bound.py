#!/usr/bin/env python3
"""Suspend only our private harness's dispatch queue to test deterministic overload and cancellation."""
from pathlib import Path
import subprocess,sys,tempfile,os
fixture=Path(__file__).with_name('test_fc_real.py').read_text()
root=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
sys.argv=[sys.argv[0],'','','',str(root)]
exec(fixture[:fixture.index('work = pathlib.Path(')])
body=HARNESS.split('static NSArray *test_sets(')[0]+r'''
#define CHECK(X) do { if (!(X)) { fprintf(stderr,"FAIL line %d: %s\n",__LINE__, #X); exit(1); } } while (0)
static int drain(NSMutableSet *seen) {
    int count=0;
    while (gFcWarmPending.count) {
        NVMTLFcWarmJob *job=gFcWarmPending.firstObject;
        CHECK(!job->started && ![seen containsObject:job->path]);
        [seen addObject:job->path];
        CHECK(!nvmtl_fcwarm_join(job->path, DISPATCH_TIME_NOW));
        CHECK(!dispatch_group_wait(job->group, DISPATCH_TIME_NOW));
        ++count;
    }
    CHECK(!gFcWarmInFlight.count);
    return count;
}
static void test_batch(NSString *ll, BOOL ca) {
    NVMTLAirDigest *ad=nvmtl_air_state(ll);
    NSString *hex=nvmtl_fcwarm_air_hex(ad);
    NSMutableSet *seen=[NSMutableSet set];
    os_unfair_lock_lock(&gFcWarmLock);
    nvmtl_fcwarm_load_locked(nil);
    for (unsigned i=0;i<25;++i) {
        NSDictionary *config=@{@"stage":@"fragment", @"entry":@"fixed_frag_demo", @"constants":@{@"0":@[@(i)]}};
        NSData *json=[NSJSONSerialization dataWithJSONObject:config options:NSJSONWritingSortedKeys error:NULL];
        [gFcWarmRecorded addObject:[NSString stringWithFormat:@"%@ %@", hex,[json base64EncodedStringWithOptions:0]]];
    }
    os_unfair_lock_unlock(&gFcWarmLock);
    nvmtl_fcwarm_kick(ll,ad,nil,ca);
    CHECK(gFcWarmWorkers==2 && gFcWarmPending.count==8 && gFcWarmInFlight.count==8);
    CHECK(gFcWarmDeferred[hex].count==(ca ? 17 : 0));
    // Full queues do not consume the saved slice. All contenders execute real admission concurrently.
    dispatch_queue_t q=dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0);
    dispatch_apply(32,q,^(size_t i){ @autoreleasepool {nvmtl_fcwarm_kick(ll,ad,nil,ca);} });
    CHECK(gFcWarmPending.count==8 && gFcWarmDeferred[hex].count==(ca ? 17 : 0));
    CHECK(drain(seen)==8);
    NSUInteger expected[]={8,8,1,0};
    for (unsigned i=0;i<4;++i) {
        dispatch_apply(32,q,^(size_t n){ @autoreleasepool {nvmtl_fcwarm_kick(ll,ad,nil,ca);} });
        CHECK(gFcWarmWorkers<=2 && gFcWarmPending.count<=8 && gFcWarmInFlight.count<=8);
        CHECK(drain(seen)==(ca ? expected[i] : 0));
    }
    CHECK(!gFcWarmDeferred.count && !gFcLive.count);
    CHECK(seen.count==(ca ? 25 : 8));
    printf("PASS %s, %lu distinct keys, max 8 pending/2 workers, 32 concurrent callers, cancellation and no duplicate admission\n",ca?"fixed_frag":"other",(unsigned long)seen.count);
}
int main(void) { @autoreleasepool {
    alarm(15);
    unsetenv("NVMTL_FCWARM_OFF");
    dispatch_queue_t q=nvmtl_fcwarm_queue();
    dispatch_suspend(q);
    test_batch(@"first-air",YES);
    test_batch(@"second-air",NO);
    dispatch_resume(q);
    dispatch_barrier_sync(q, ^{});
    CHECK(gFcWarmWorkers==0 && !gFcWarmInFlight.count && !gFcWarmPending.count);
    puts("PASS worker teardown");
    return 0;
}}
'''
with tempfile.TemporaryDirectory() as directory:
    exe=Path(directory)/'bounded'
    subprocess.run(['xcrun','clang','-x','objective-c','-O1','-fobjc-arc','-w','-','-framework','Foundation','-o',str(exe)],input=body,text=True,check=True)
    subprocess.run([str(exe)],env=dict(os.environ,TEST_CACHE=directory),timeout=20,check=True)
