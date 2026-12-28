#!/usr/bin/env python3
"""Exercise the production display power transitions without a display change."""
import pathlib
import subprocess
import tempfile

root = pathlib.Path(__file__).resolve().parents[1]
source = (root / 'kexts/NVRMFB/fb/nvrm-fb.cpp').read_text()
start = source.index('bool NVRMNVDAFramebuffer::setHeadPower(')
audio = (root / 'kexts/NVRMFB/fb/nvrm-audio-auto.inc').read_text()
fields = source[source.index('    struct DpmsAudio {'):source.index('    bool sameDpmsAudio() const;') + len('    bool sameDpmsAudio() const;')]
callback = source[source.index('    static void eventCallback('):source.index('    static void hotplugKick(')]
helpers = source[source.index('bool NVRMNVDAFramebuffer::dpmsAudioSinkReady()'):source.index('// Display sleep turns the head off')]
mode_start = source.index('    UInt32 fWakeModeSink =')
mode_state = source[mode_start:source.index('#endif', mode_start)]
timing = source[source.index('bool NVRMNVDAFramebuffer::dtIsCurrent('):source.index('static void dtRasterTurned(')]
gpu_event = source.index('if (functionName && functionName->isEqualTo("NVRMGpuPower"))')
gpu_epoch = source[source.index('\n',gpu_event):source.index('        invalidateDdc();',gpu_event)]
assert '__atomic_add_fetch(&gWakeModeGeneration,' in gpu_epoch
assert '__atomic_add_fetch(&gWakeModeGeneration,' in callback
assert '__atomic_add_fetch(&fGpuPowerGeneration,' in gpu_epoch
assert '__atomic_add_fetch(&gDpmsHpdGeneration,' in source
assert '__atomic_add_fetch(&fGpuPowerGeneration,' in source
assert 'if (notify) me->notifyConnectionChanged(0);' in audio
assert 'notify = changed;' in audio
comparison = audio[audio.index('bool changed = me->fAudioValid'):audio.index('        me->setProperty("NVRMFBDisplayAudioSource"')]
refresh = audio[audio.index('void NVRMNVDAFramebuffer::refreshDisplayAudioProperties()'):audio.index('bool NVRMNVDAFramebuffer::audioReady(')]
methods = source[start:source.index('IOReturn NVRMNVDAFramebuffer::setAttribute(', start)]
head_off = source[source.index('bool NVRMNVDAFramebuffer::headOff()'):start]
assert 'submitConfig(cfg, rep, NV_TRUE)' in head_off
assert 'fKms->applyModeSetConfig' not in head_off
# the wake retry lives after the GPU-back callback, outside the power methods; it is cut out whole so the real backoff is run
wake_retry = source[source.index('void NVRMNVDAFramebuffer::wakeRetry()'):source.index('IOReturn NVRMNVDAFramebuffer::setAttributeForConnection(')]
assert 'scheduleCall(fGpuWake, deadline)' in wake_retry
connection = source[source.index('IOReturn NVRMNVDAFramebuffer::setAttributeForConnection('):]
# per-connection power stays the 1.14.7 no-op success: head power follows setPowerState only
connection_power = connection[:connection.index('switch (attribute)')]
assert 'return kIOReturnSuccess' in connection_power and 'setHeadPower' not in connection_power
fixture = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
static inline void nvu_copy(void *d, const void *s, size_t n) { memcpy(d,s,n); }
#include "nvrm_audio_match.h"
using NvU8 = uint8_t;
using NvU16 = uint16_t;
using UInt32 = uint32_t;
using NvU32 = uint32_t;
using NvKmsKapiConnector = unsigned;
using NvKmsKapiDisplay = unsigned;
static UInt32 gDpmsHpdGeneration = 0;
static unsigned option = 0;
static bool supplied = false;
enum { NVKMS_EVENT_TYPE_DPY_CHANGED=1,NVKMS_EVENT_TYPE_DYNAMIC_DPY_CONNECTED=2,
       NVKMS_EVENT_TYPE_FLIP_OCCURRED=3,NVKMS_KAPI_LAYER_PRIMARY_IDX=0 };
struct NvKmsKapiEvent { int type; struct { struct { unsigned head,layer; } flipOccurred; } u; };
static unsigned kicks = 0;
static int sFlipLatched[8] = {};
static void OSIncrementAtomic(int *v) { ++*v; }
static void flipWake(unsigned) {}
static void hotplugKick() { ++kicks; }
static bool duringReflip = false, duringHeadOff = false;
static uint64_t ticks = 1000;
#if NVRMFB_WAKE_MODE_REMAP
static UInt32 gWakeModeGeneration = 1;
static uint64_t mach_absolute_time() { return ticks; }
using IODisplayModeID = int32_t;
constexpr UInt32 kIOScaleSwapAxes = 4, kIOScaleRotateFlags = 7, kIODynamicRangeHDR10 = 2;
struct IODetailedTimingInformationV2 {
    UInt32 detailedTimingModeID=0x80001025u, horizontalActive=2560, verticalActive=1440;
    UInt32 horizontalScaled=4352, verticalScaled=2448, pixelClock=399840000;
    UInt32 horizontalBlanking=160, verticalBlanking=30, horizontalSyncOffset=48, verticalSyncOffset=3;
    UInt32 horizontalSyncPulseWidth=32, verticalSyncPulseWidth=5;
    UInt32 scalerFlags=0, dynamicRange=0, horizontalSyncConfig=1, verticalSyncConfig=0;
};
#endif
static bool PE_parse_boot_argn(const char* name, uint32_t *value, unsigned long) {
    assert(!strcmp(name, "nvfbwakeaudio"));
    *value = option;
    return supplied;
}
static int gNDpy = 1;
enum { NVKMS_KAPI_EDID_BUFFER_SIZE = 2048 };
static struct Display {
    bool connected = true, internal = false, mst = false;
    unsigned handle = 0x200, connector = 2, hdaConnectorType = 0x400, edidSize = 256;
    NvU8 edid[NVKMS_KAPI_EDID_BUFFER_SIZE] = {};
} gDpy[1];

#include <mutex>
using IOReturn=int;
struct IOService {};
enum { kIOPMAckImplied=0, kIOFBNotifyDidPowerOn=1, kIOFBNotifyWillPowerOff=2 };
static bool disabled=false, lockAvailable=true;
static std::recursive_mutex displayLock;
using IORecursiveLock = std::recursive_mutex;
static IORecursiveLock *startLock() { return &displayLock; }
static bool IORecursiveLockHaveLock(IORecursiveLock *) { return lockAvailable; }
static void *IOThreadSelf() { static char thread; return &thread; }
enum { THREAD_UNINT=0 };
static void IORecursiveLockSleep(IORecursiveLock *,void *,unsigned) { assert(false && "unexpected concurrent power-policy fixture"); }
static void IORecursiveLockWakeup(IORecursiveLock *,void *,bool) {}
HEAD_GATE_INCLUDE
struct NVRMDisplayGate {
    NVRMDisplayGate() { displayLock.lock(); }
    ~NVRMDisplayGate() { displayLock.unlock(); }
    bool valid() { return lockAvailable; }
};
static bool PE_parse_boot_argn(const char*,char*,unsigned long) { return disabled; }
static int OSAddAtomic(int n,int *value) { int old=*value;*value+=n;return old; }
#define FBLOG(...) ((void)0)
// stand-ins for the wake retry's timer: it records the delay it was asked for instead of scheduling a thread call
#define kMillisecondScale 1
static unsigned scheduled=0, lastMs=0;
#define kSecondScale 1000
static void clock_interval_to_deadline(unsigned n,int scale,uint64_t *deadline) {
    assert(scale==kMillisecondScale || scale==kSecondScale);
    *deadline = scale==kSecondScale ? ticks+n*1000u : n;
}
#define FBLOGV(...) ((void)0)
struct NVRMNVDAFramebuffer {
    NVRMHeadGateState fPrimaryGate;
    DPMS_FIELDS
    DPMS_EVENTS
    void gpuEvent() {
        REAL_GPU_EPOCH
    }
#if NVRMFB_WAKE_MODE_REMAP
    bool fRotationEnabled=false, fHdrActive=false;
    unsigned fTransform=0, fCurTransform=0, fModeDepth=0, fNDT=1;
    NvU32 fW=4352, fH=2448, fRasterW=2560, fRasterH=1440;
    IODisplayModeID fCurId=IODisplayModeID(0x80001025u);
    IODetailedTimingInformationV2 fCurDT={}, fDT[2]={};
    struct {
        struct {
            UInt32 refreshRate=100000, pixelClockHz=399840000, hTotal=2720, vTotal=1470;
            UInt32 hSyncStart=2608, hSyncEnd=2640, vSyncStart=1443, vSyncEnd=1448;
            struct { bool hSyncPos=true, vSyncPos=false; } flags;
        } timings;
    } fMode;
    bool surroundActive() const { return fSurActive; }
    bool dtIsCurrent(const IODetailedTimingInformationV2 &) const;
    void dtSurfaceSize(const IODetailedTimingInformationV2 *, NvU32 *, NvU32 *) const;
    REAL_MODE_STATE
#endif
    bool fOwnsHead=true, fInternal=false, fDpyLost=false, fEdidSwapped=false, fStandby=false;
    bool fSurActive=false, fSurBuilding=false, fSurQuarantined=false, fAudioValid=true;
    unsigned fIndex=0, fDisplay=0x200, fConnector=2, fEdidSize=256, fDdcSinkGeneration=1;
    uint64_t fAudioGeneration=7;
    unsigned fAudioAttempt=1, audioRefresh=0;
    void *fAudioCall=this, *fAudioReady=this, *fCodecReady=this;
    NvU8 fAudioCodec[4]={0,1,4,0}, fEdid[NVKMS_KAPI_EDID_BUFFER_SIZE]={};
    static void audioFire() {}
    static void *nvrmfbCall(void (*)(),void *) { assert(false); return nullptr; }
    void refreshDisplayAudioProperties();
    bool match(const uint8_t *chosen, bool valid=true) {
        auto me = this;
        DPMS_COMPARE
        return changed;
    }
    NVRMHeadGateState &primaryGate() { return fPrimaryGate; }
    bool fHidden=false;
    bool fHeadSlept=false, fModeSet=true, sleepOK=true, wakeOK=true;
    bool fPowerOn=true, pagingState=true, fSysSlept=false, gpuReady=true;
    unsigned familyWakes=0;
    void *fSurf=this;
    unsigned fHead=0, sleeps=0, wakes=0, notifications=0, audioPublishes=0;
    void publishDisplayAudioProperties() { audioPublishes++; fAudioValid=false; ++fAudioGeneration; }
    unsigned ddcCalls=0; bool ddcLast=true;
    void ddcSetPowered(bool on) { ddcCalls++; ddcLast=on; }   // DDC/CI follows display power (w29-display)
    int fStopping=0, fReflipRc=0;
    void *fGpuWake=(void*)1; unsigned fWakeRetries=0;
    void scheduleCall(void *call,uint64_t ms) { if(call==fAudioCall) { ++audioRefresh; return; } scheduled++; lastMs=(unsigned)ms; }
    void wakeRetry();
    bool headOff() {
        ++sleeps;
        if (duringHeadOff) {
            NvKmsKapiEvent changed{NVKMS_EVENT_TYPE_DPY_CHANGED,{}};
            eventCallback(&changed);
        }
        return sleepOK;
    }
    bool reflip() {
        ++wakes;
        if (duringReflip) {
            NvKmsKapiEvent changed{NVKMS_EVENT_TYPE_DPY_CHANGED,{}};
            eventCallback(&changed);
        }
        return wakeOK;
    }
    void handleEvent(int event) { if(event==kIOFBNotifyDidPowerOn) notifications++; }
    bool rmGpuReady() { return gpuReady; }
    void familyDidWake() { familyWakes++; notifications++; pagingState=true; }
    bool hasLinkDepth = true;
    void removeProperty(const char *name) {
        assert(!__builtin_strcmp(name, "NVRMLastModeLinkBpc"));
        hasLinkDepth = false;
    }
    bool setHeadPower(bool awake);
    IOReturn setPowerState(unsigned long ordinal,IOService *device);
};
'''
checks = r'''
static void sink(NVRMNVDAFramebuffer &f) {
    gNDpy = 1;
    gDpy[0] = Display{};
    memset(f.fEdid+1,255,6);
    f.fEdid[126]=1;
    f.fEdid[127]=5;
    memcpy(gDpy[0].edid, f.fEdid, f.fEdidSize);
}
template<class Change> static void cycle(Change change, bool expectRefresh) {
    NVRMNVDAFramebuffer f;
    sink(f);
    f.setPowerState(0,nullptr);
    assert(f.fHeadSlept && f.sleeps == 1);
    change(f);
    if (f.wakeOK == false) {
        assert(!f.setHeadPower(true));
        assert(f.fHeadSlept && !f.audioRefresh && !f.audioPublishes);
        f.wakeOK = true;
    }
    const auto gen = f.fAudioGeneration;
    f.setPowerState(1,nullptr);
    assert(!f.fHeadSlept && !f.fDpmsAudio.armed && f.notifications == 1);
    assert(f.audioRefresh==expectRefresh && f.audioPublishes==!expectRefresh);
    assert(f.fAudioGeneration == gen+1);
    const uint8_t saved[4]={0,1,4,0}, updated[4]={0,1,5,0};
    assert(f.match(saved)==!expectRefresh);
    assert(f.match(updated));
    assert(!f.match(updated));
    assert(f.match(updated,false));
    assert(f.setHeadPower(true) && f.audioRefresh + f.audioPublishes == 1);
}
enum class Event {
    None, HeadOff, Asleep, Reflip, AfterWake, Frame, Gpu, Sink, Audio,
    FailedSleep, FailedWake, Retry, Expired, DifferentTiming
};
static void combined(Event e) {
    NVRMNVDAFramebuffer f;
    sink(f);
    const auto hpd = gDpmsHpdGeneration;
    const auto before = kicks;
    const auto gpu = f.fGpuPowerGeneration;
    const auto frame = sFlipLatched[0];
#if NVRMFB_WAKE_MODE_REMAP
    const auto mode = gWakeModeGeneration;
    assert(!f.canRemapWakeTiming());
#endif
    const bool unplug = e==Event::HeadOff || e==Event::Asleep || e==Event::Reflip || e==Event::AfterWake;
    const bool failed = e==Event::FailedSleep || e==Event::FailedWake;
    f.sleepOK = e!=Event::FailedSleep;
    f.wakeOK = e!=Event::FailedWake && e!=Event::Retry;
    duringHeadOff = e==Event::HeadOff;
    f.setPowerState(0,nullptr);
    duringHeadOff = false;
    assert(f.fHeadSlept==f.sleepOK && f.sleeps==1);
#if NVRMFB_WAKE_MODE_REMAP
    assert(!f.fWakeModeDeadline && !f.canRemapWakeTiming());
#endif
    NvKmsKapiEvent changed{NVKMS_EVENT_TYPE_DYNAMIC_DPY_CONNECTED,{}};
    if (e==Event::Asleep) f.eventCallback(&changed);
    if (e==Event::Gpu) f.gpuEvent();
    if (e==Event::Sink) ++f.fDdcSinkGeneration;
    if (e==Event::Audio) ++f.fAudioGeneration;
    if (e==Event::Frame) {
        NvKmsKapiEvent flip{NVKMS_EVENT_TYPE_FLIP_OCCURRED,{}};
        f.eventCallback(&flip);
    }
    duringReflip = e==Event::Reflip;
    f.fPowerOn=true;
    assert(f.setHeadPower(true)==f.wakeOK);
    duringReflip = false;
    if (e==Event::Retry) {
        assert(f.fHeadSlept && !f.audioRefresh && !f.audioPublishes);
#if NVRMFB_WAKE_MODE_REMAP
        assert(!f.fWakeModeDeadline && !f.canRemapWakeTiming());
#endif
        f.wakeOK=true;
        assert(f.setHeadPower(true));
    }
    if (e==Event::AfterWake) {
#if NVRMFB_WAKE_MODE_REMAP
        assert(f.canRemapWakeTiming());
#endif
        f.eventCallback(&changed);
    }
    assert(gDpmsHpdGeneration==hpd+unsigned(unplug) && kicks==before+unsigned(unplug));
    assert(f.fGpuPowerGeneration==gpu+unsigned(e==Event::Gpu));
    assert(sFlipLatched[0]==frame+int(e==Event::Frame));
    const bool refresh = !failed && NVRMFB_DPMS_AUDIO_DEFAULT==1 &&
        (!unplug || e==Event::AfterWake) && e!=Event::Gpu && e!=Event::Sink && e!=Event::Audio;
    assert(f.audioRefresh==unsigned(refresh) && f.audioPublishes==unsigned(!failed && !refresh));
    assert(f.fHeadSlept==(e==Event::FailedWake));
    assert(f.wakes==(e==Event::FailedSleep ? 0u : e==Event::Retry ? 2u : 1u));
#if NVRMFB_WAKE_MODE_REMAP
    assert(gWakeModeGeneration==mode+unsigned(unplug || e==Event::Gpu));
    const bool eligible = !failed && !unplug && e!=Event::Gpu && e!=Event::Sink;
    assert(f.canRemapWakeTiming()==eligible);
    f.fDT[0]=f.fCurDT;
    f.fDT[0].detailedTimingModeID=0x80003025u;
    if (e==Event::DifferentTiming) --f.fDT[0].pixelClock;
    if (e==Event::Expired) {
        assert(f.fWakeModeDeadline==ticks+5000);
        ticks+=5000;
        assert(!f.canRemapWakeTiming());
    }
    f.remapWakeTiming(1);
    const bool remapped = eligible && e!=Event::DifferentTiming && e!=Event::Expired;
    assert(UInt32(f.fCurId)==(remapped ? 0x80003025u : 0x80001025u));
    assert(f.fCurDT.detailedTimingModeID==UInt32(f.fCurId));
#endif
}
int main() {
    for (int n=0; n<=int(Event::DifferentTiming); ++n) combined(Event(n));
    printf("PASS audio-default=%d remap=%d: 14 combined DPMS cases, HPD during head-off, asleep, reflip and after wake, real callbacks and timing guards\n",NVRMFB_DPMS_AUDIO_DEFAULT,NVRMFB_WAKE_MODE_REMAP);

    auto noop = [](auto&){};
    cycle(noop,NVRMFB_DPMS_AUDIO_DEFAULT == 1);
    supplied=true;
    cycle(noop,false);
    option=2;
    cycle(noop,false);
    option=1;
    cycle(noop,true);
    cycle([](auto& f){ f.wakeOK=false; },true);
    cycle([](auto& f){ f.fSysSlept=true; },false);
    cycle([](auto& f){ ++f.fGpuPowerGeneration; },false);
    cycle([](auto&){ ++gDpmsHpdGeneration; },false);
    cycle([](auto& f){ ++f.fDdcSinkGeneration; },false);
    cycle([](auto& f){ ++f.fAudioGeneration; },false);
    cycle([](auto& f){ ++f.fAudioCodec[2]; },false);
    cycle([](auto& f){ f.fAudioValid=false; },false);
    cycle([](auto& f){ f.fEdidSwapped=true; },false);
    cycle([](auto& f){ f.fDpyLost=true; },false);
    cycle([](auto& f){ f.fEdidSize=0; },false);
    cycle([](auto& f){ f.fEdid[128]=1; },false);
    cycle([](auto& f){ f.fEdid[128]=1; f.fEdid[255]=255; memcpy(gDpy[0].edid,f.fEdid,256); },false);
    cycle([](auto& f){ gDpy[0].connector=++f.fConnector; },false);
    cycle([](auto& f){ gDpy[0].handle=++f.fDisplay; },false);
    cycle([](auto&){ gDpy[0].hdaConnectorType=0x800; },false);
    cycle([](auto&){ gDpy[0].mst=true; },false);
    cycle([](auto&){ gDpy[0].connected=false; },false);
    cycle([](auto&){ gNDpy=2; },false);
    cycle([](auto& f){ f.fCodecReady=nullptr; },false);
    cycle([](auto& f){ f.fAudioReady=nullptr; },false);
    cycle([](auto& f){ f.fAudioCall=nullptr; },false);
    cycle([](auto& f){ f.fInternal=true; },false);
    cycle([](auto& f){ f.fOwnsHead=false; },false);
    cycle([](auto& f){ f.fSurActive=true; },false);
    cycle([](auto& f){ f.fEdidSize=2049; },false);
    cycle([](auto& f){ f.fEdid[126]=0; f.fEdid[127]=6; memcpy(gDpy[0].edid,f.fEdid,256); },false);
    cycle([](auto& f){ f.fEdid[128]=1; memcpy(gDpy[0].edid,f.fEdid,256); },false);
    const unsigned serial=gDpmsHpdGeneration;
    const auto previousLatches=sFlipLatched[0];
    kicks=0;
    cycle([](auto& f){ NvKmsKapiEvent e{NVKMS_EVENT_TYPE_DYNAMIC_DPY_CONNECTED,{}}; f.eventCallback(&e); },false);
    assert(kicks==1 && gDpmsHpdGeneration==serial+1);
    duringReflip=true;
    cycle(noop,false);
    duringReflip=false;
    assert(kicks==2 && gDpmsHpdGeneration==serial+2);
    cycle(noop,true);
    NvKmsKapiEvent event{NVKMS_EVENT_TYPE_DPY_CHANGED,{}};
    NVRMNVDAFramebuffer::eventCallback(&event);
    assert(kicks==3 && gDpmsHpdGeneration==serial+3);
    event.type=NVKMS_EVENT_TYPE_FLIP_OCCURRED;
    NVRMNVDAFramebuffer::eventCallback(&event);
    assert(kicks==3 && gDpmsHpdGeneration==serial+3 && sFlipLatched[0]==previousLatches+1);
    option=0;
    printf("PASS default=%d: DPMS audio cycles, actual callback before/during/after reflip, unchanged and changed codecs, no false HPD on flip\n",NVRMFB_DPMS_AUDIO_DEFAULT);

    NVRMNVDAFramebuffer f;
    assert(f.setHeadPower(true) && !f.wakes);
    f.sleepOK=false; assert(!f.setHeadPower(false) && !f.fHeadSlept && f.hasLinkDepth);
    f.sleepOK=true; assert(f.setHeadPower(false) && f.fHeadSlept && !f.hasLinkDepth);
    unsigned sleeps=f.sleeps; assert(f.setHeadPower(false) && f.sleeps==sleeps);
    f.wakeOK=false; f.setPowerState(1,nullptr);
    // a failed wake stays retryable, and WindowServer is still told the display is on (1.14.7 behaviour)
    assert(f.fHeadSlept && f.wakes==1 && f.notifications==1);
    // the display's audio is published again only once the head really is back (PR #366)
    assert(f.audioPublishes==0);
    // the refused wake scheduled one retry at 250 ms; further refusals back off 500, 1000, 2000, 2000 ... and stop after 8 per sleep
    assert(scheduled==1 && lastMs==250 && f.fWakeRetries==1);
    { const unsigned want[]={500,1000,2000,2000,2000,2000,2000};
      for (unsigned i=0;i<7;i++) { f.wakeRetry(); assert(scheduled==2+i && lastMs==want[i]); } }
    assert(f.fWakeRetries==8); f.wakeRetry(); assert(scheduled==8 && f.fWakeRetries==8);   // the ninth is not scheduled
    f.wakeOK=true; f.setPowerState(1,nullptr);
    assert(!f.fHeadSlept && f.wakes==2 && f.notifications==2 && f.audioPublishes==1);
    // a good wake clears the count, and a head that is awake is never retried
    assert(f.fWakeRetries==0); { const unsigned sc=scheduled; f.wakeRetry(); assert(scheduled==sc); }
    f.setPowerState(1,nullptr); assert(f.wakes==2);
    f.setPowerState(0,nullptr); assert(f.fHeadSlept);
    // -nvrmnodpms: display sleep leaves the head on, but a head that is off (GPU standby) is still lit again
    disabled=true; unsigned wakes=f.wakes;
    assert(f.setHeadPower(true) && !f.fHeadSlept && f.wakes==wakes+1);
    sleeps=f.sleeps; assert(f.setHeadPower(false) && !f.fHeadSlept && f.sleeps==sleeps);
    wakes=f.wakes;
    disabled=false; f.fStopping=1; assert(!f.setHeadPower(true)); f.fStopping=0;
    lockAvailable=false; assert(!f.setHeadPower(true)); lockAvailable=true;
    assert(f.setHeadPower(true) && !f.fHeadSlept);
    f.fModeSet=false; assert(f.setHeadPower(false) && !f.fHeadSlept);
    f.fModeSet=true;
    // system sleep: NVRM already put the GPU in standby, so the head counts as off without a push to NVKMS
    f.gpuReady=false; sleeps=f.sleeps; f.setPowerState(0,nullptr);
    assert(f.fHeadSlept && f.sleeps==sleeps && !f.fPowerOn);
    // a display wake before NVRM resumed the GPU pushes nothing and leaves the head for NVRM's resume to light
    wakes=f.wakes; unsigned notes=f.notifications; f.setPowerState(1,nullptr);
    assert(f.fHeadSlept && f.wakes==wakes && f.fPowerOn && f.notifications==notes+1 && !f.familyWakes);
    // the first power-on after a system sleep lights the head and does the family's wake work once
    f.setPowerState(0,nullptr); f.gpuReady=true; f.fSysSlept=true; f.pagingState=false;
    notes=f.notifications; f.setPowerState(1,nullptr);
    assert(!f.fHeadSlept && f.wakes==wakes+1 && f.familyWakes==1 && !f.fSysSlept && f.pagingState);
    assert(f.notifications==notes+1);
    f.setPowerState(1,nullptr); assert(f.familyWakes==1 && f.notifications==notes+2);
    // DDC/CI is told about every power transition, awake or asleep, so a sleeping monitor is not sent commands
    unsigned dc=f.ddcCalls; f.setPowerState(0,nullptr); assert(f.ddcCalls==dc+1 && !f.ddcLast);
    f.setPowerState(1,nullptr); assert(f.ddcCalls==dc+2 && f.ddcLast);
    puts("PASS: failed sleep, failed wake retry with notification, audio republished only on a real wake, connection power no-op, repeated requests, opt-out, shutdown, unavailable gate, GPU standby, wake before resume, system wake");
}
'''
with tempfile.TemporaryDirectory() as directory:
    path = pathlib.Path(directory)
    include = '#include "' + str(root / 'kexts/NVRMFB/fb/nvrm-head-gate.h') + '"'
    host = (fixture.replace('HEAD_GATE_INCLUDE',include).replace('DPMS_EVENTS',callback)
            .replace('DPMS_FIELDS',fields).replace('DPMS_COMPARE',comparison)
            .replace('REAL_GPU_EPOCH',gpu_epoch).replace('REAL_MODE_STATE',mode_state))
    (path / 'test.cpp').write_text(host + '\n#if NVRMFB_WAKE_MODE_REMAP\n' + timing + '\n#endif\n'
                                   + helpers + refresh + methods + wake_retry + checks)
    for opt, remap in ((0,0),(1,0),(0,1),(1,1)):
        subprocess.run(['clang++','-std=c++17','-I'+str(root / 'kexts/NVRMFB'),'-pthread',
                        '-DNVRMFB_DPMS_AUDIO_DEFAULT='+str(opt),'-DNVRMFB_WAKE_MODE_REMAP='+str(remap),'-O1','-fsanitize=address,undefined',
                        '-fno-sanitize-recover=all',str(path / 'test.cpp'),'-o',str(path/'test')],check=True)
        subprocess.run([str(path/'test')],check=True)
