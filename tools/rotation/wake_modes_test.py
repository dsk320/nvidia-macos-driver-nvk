#!/usr/bin/env python3
"""Run merged DPMS audio, HPD callback and timing methods with no real display IO."""
from pathlib import Path
import runpy
from unittest.mock import patch
from test_support import FB, ROOT, method, run

# Reuse the upstream CoreDisplay test doubles and the full rotation suite.
with patch("test_support.run") as capture:
    runpy.run_path(str(Path(__file__).with_name('native_modes_test.py')))
    fixture = capture.call_args.args[0]
state = FB[FB.index('    UInt32 fWakeModeSink ='):FB.index('#endif',FB.index('    UInt32 fWakeModeSink ='))]
invalidate = FB[FB.index('    __atomic_store_n(&fWakeModeDeadline'):FB.index('#endif', FB.index('    __atomic_store_n(&fWakeModeDeadline'))]
head = method(FB,'bool NVRMNVDAFramebuffer::setHeadPower(')
audio = (ROOT / 'kexts/NVRMFB/fb/nvrm-audio-auto.inc').read_text()
audio_fields = FB[FB.index('    struct DpmsAudio {'):FB.index('    bool sameDpmsAudio() const;')+len('    bool sameDpmsAudio() const;')]
callback = method(FB,'    static void eventCallback(')
assert '__atomic_add_fetch(&gWakeModeGeneration,' in callback
assert '__atomic_add_fetch(&gDpmsHpdGeneration,' in callback
helpers = '\n'.join(method(FB,s) for s in [
    'bool NVRMNVDAFramebuffer::dpmsAudioSinkReady()',
    'void NVRMNVDAFramebuffer::snapshotDpmsAudio()',
    'bool NVRMNVDAFramebuffer::sameDpmsAudio()'])
helpers += '\n'+method(audio,'void NVRMNVDAFramebuffer::refreshDisplayAudioProperties()')
globals_ = r'''
#include "../nvrm_audio_match.h"
using NvU8=uint8_t;using NvU16=uint16_t;
using NvKmsKapiConnector=unsigned;using NvKmsKapiDisplay=unsigned;
enum { NVKMS_EVENT_TYPE_DPY_CHANGED=1,NVKMS_EVENT_TYPE_DYNAMIC_DPY_CONNECTED=2,
       NVKMS_EVENT_TYPE_FLIP_OCCURRED=3,NVKMS_KAPI_LAYER_PRIMARY_IDX=0,
       NVKMS_KAPI_EDID_BUFFER_SIZE=2048 };
struct NvKmsKapiEvent {int type;struct {struct {unsigned head,layer;} flipOccurred;} u;};
static UInt32 gDpmsHpdGeneration=0;
static unsigned kicks=0;
static int sFlipLatched[8]={};
static void OSIncrementAtomic(int *v){++*v;}
static void flipWake(unsigned){}
static void hotplugKick(){++kicks;}
static int gNDpy=1;
static struct Display {
 bool connected=true,internal=false,mst=false;
 unsigned handle=1,connector=2,hdaConnectorType=0x400,edidSize=256;
 NvU8 edid[NVKMS_KAPI_EDID_BUFFER_SIZE]={};
} gDpy[1];
static int audioOverride=-1;
static bool PE_parse_boot_argn(const char *name,uint32_t *value,unsigned long){
 assert(!strcmp(name,"nvfbwakeaudio"));
 if(audioOverride<0)return false;
 *value=unsigned(audioOverride);return true;
}
struct NVRMDisplayGate { NVRMDisplayGate(){} bool valid() const {return true;} };
struct NVRMHeadGate { NVRMHeadGate(int, IOReturn, bool){} bool valid(){return true;} };
static int startLock(){return 0;}
static int OSAddAtomic(int, int *value){return *value;}
static bool noDPMS=false;
static bool PE_parse_boot_argn(const char*,char*,unsigned long){return noDPMS;}
static uint64_t tick=1000;
#if NVRMFB_WAKE_MODE_REMAP
static UInt32 gWakeModeGeneration = 1;
static uint64_t mach_absolute_time(){return tick;}
static void clock_interval_to_deadline(unsigned n,int scale,uint64_t *end){assert(scale==kSecondScale);*end=tick+n*1000;}
#endif
'''
fields = r'''
 void *fSurf=this;
 bool fPowerOn=true,fSysSlept=false,fHeadSlept=false,fDpyLost=false,fEdidSwapped=false;
 UInt32 fEdidSize=256, fDdcSinkGeneration=3, fWakeRetries=0;
 bool sleepOK=true,flipOK=true,gpuReady=true;
 bool rmGpuReady(){return gpuReady;}
 bool fOwnsHead=true,fInternal=false,fSurActive=false,fSurBuilding=false,fSurQuarantined=false,fAudioValid=true;
 unsigned fConnector=2, fAudioAttempt=1, publishesAudio=0,offEvent=0,flipEvent=0,refreshEvent=0;
 uint64_t fAudioGeneration=7;
 void *fAudioCall=this,*fAudioReady=this,*fCodecReady=this;
 NvU8 fAudioCodec[4]={0,1,4,0}, fEdid[NVKMS_KAPI_EDID_BUFFER_SIZE]={};
 static void audioFire(){}
 static void *nvrmfbCall(void (*)(),void *){assert(false);return nullptr;}
 static void inject(unsigned type){
  if(type){NvKmsKapiEvent e{int(type),{}};eventCallback(&e);}
 }
 bool headOff(){inject(offEvent);return sleepOK;}
 bool reflip(){inject(flipEvent);return flipOK;}
 void publishDisplayAudioProperties(){++publishesAudio;fAudioValid=false;++fAudioGeneration;}
 void scheduleCall(void *which,uint64_t delay){
  assert(which==fAudioCall&&!delay);++audioRefreshes;inject(refreshEvent);
 }
 bool setHeadPower(bool);
'''
fixture=fixture.replace(' void refreshDisplayAudioProperties(){++audioRefreshes;}',' void refreshDisplayAudioProperties();')
fixture=fixture.replace('struct NVRMNVDAFramebuffer{',globals_+'\nstruct NVRMNVDAFramebuffer{\n'+fields+audio_fields+'\n'+callback+'\n'+
                        '#if NVRMFB_WAKE_MODE_REMAP\n'+state+'#endif\n')
fixture=fixture.replace('  fHdrActive=hdr;', '#if NVRMFB_WAKE_MODE_REMAP\n'+invalidate+'#endif\n  fHdrActive=hdr;')
fixture=fixture.replace('int main(){',helpers+'\n'+head+'\nstatic void testWake();\nint main(){ testWake();')
checks = r'''
static constexpr unsigned oldId=0x80007025u, midId=0x80002025u, newId=0x80003025u;
static constexpr unsigned bootId=0x10000u;
static auto desk(unsigned id){
 // 2720 x 1470 x 100 = 399840000 pixels/s, as in the P360 trace.
 auto d=timing(2560,1440,100,0,id); d.verticalBlanking=30; d.pixelClock=399840000;
 d.horizontalScaled=4352; d.verticalScaled=2448;return d;
}
static void init(NVRMNVDAFramebuffer &f){
 gDpy[0]=Display{};
 memset(f.fEdid+1,255,6);f.fEdid[126]=1;f.fEdid[127]=5;
 memcpy(gDpy[0].edid,f.fEdid,f.fEdidSize);
 f.fRotationEnabled=false;f.fBootW=2560;f.fBootH=1440;
 auto b=timing(2560,1440,60,0,bootId);f.dtToKapi(&b,&f.fBootMode);
 f.extraTimings.push_back(b);f.extraTimings.push_back(timing(2560,1440,75,0,0x10a00));
 adopt(f,desk(oldId));assert(f.fMode.timings.refreshRate==100000);
}
static void wake(NVRMNVDAFramebuffer &f){
 assert(f.setHeadPower(false));assert(f.setHeadPower(true));
}
static unsigned rebuild(NVRMNVDAFramebuffer &f, const IODetailedTimingInformationV2 &d){
 OSArray rows;rows.values.emplace_back(d);assert(f.setDetailedTimings(&rows)==0);
 return (unsigned)f.fCurId;
}
static void testSequence(){
 NVRMNVDAFramebuffer f;init(f);wake(f);
 assert(f.setDetailedTimings(nullptr)==0&&f.fNDT==0);
 std::vector<IODisplayModeID> ids(f.getDisplayModeCount());
 assert(f.getDisplayModes(ids.data())==0);
 unsigned count=0;for(auto id:ids)if((unsigned)id==oldId)count++;
 assert(count==NVRMFB_WAKE_MODE_REMAP);
 auto before=f.switches;tick+=1152;
 unsigned first=rebuild(f,desk(midId));
#if NVRMFB_WAKE_MODE_REMAP
 assert(first==midId);stableCurrent(f,midId);
 tick+=901;assert(rebuild(f,desk(newId))==newId);stableCurrent(f,newId);
 assert(f.fDT[f.dtIndex(newId)].pixelClock==399840000);
 assert(f.setDisplayMode(newId,0)==0&&f.switches==before);
 assert(f.fW==4352&&f.fH==2448&&f.fRasterW==2560&&f.fRasterH==1440);
 assert(f.setDisplayMode(0x10a00,0)==0&&f.switches==before+1&&f.fMode.timings.refreshRate==75000);
 assert(f.setDisplayMode(newId,0)==0&&f.switches==before+2&&f.fMode.timings.refreshRate==100000);
 assert(rebuild(f,desk(midId))==bootId); // a real commit disarms the wake-only rule
#else
 assert(first==bootId&&f.switches==before); // reproduces original boot-raster mismatch
 assert(rebuild(f,desk(newId))==bootId);
#endif
}
static void testCombined(){
 constexpr bool audioOn=NVRMFB_DPMS_AUDIO_DEFAULT!=0;
 constexpr bool modesOn=NVRMFB_WAKE_MODE_REMAP!=0;
 // Run the actual event callback on both sides of the audio decision.
 for(unsigned type:{1u,2u})for(unsigned phase=0;phase<7;phase++){
  NVRMNVDAFramebuffer f;init(f);
  auto initialKicks=kicks,serial=gDpmsHpdGeneration,refresh=f.audioRefreshes;
#if NVRMFB_WAKE_MODE_REMAP
  auto modeSerial=gWakeModeGeneration;
#endif
  if(phase==0)f.inject(type); // already settled before the DPMS snapshot
  if(phase==1)f.offEvent=type;
  assert(f.setHeadPower(false)&&f.fHeadSlept);
  assert(f.fDpmsAudio.armed==audioOn);
  if(phase==2)f.inject(type);
  if(phase==3)f.flipEvent=type;
  if(phase==4)f.refreshEvent=type; // during in-place refresh, after the decision
  assert(f.setHeadPower(true)&&!f.fHeadSlept&&!f.fDpmsAudio.armed);
  if(phase==4&&!audioOn)f.inject(type);
  if(phase==5)f.inject(type);
  if(phase==6){
   assert(rebuild(f,desk(midId))==(modesOn?midId:bootId));
   f.inject(type);
  }
  bool inPlace=audioOn&&(phase==0||phase>=4);
  assert(f.audioRefreshes==refresh+inPlace&&f.publishesAudio==!inPlace);
  assert(gDpmsHpdGeneration==serial+1&&kicks==initialKicks+1);
#if NVRMFB_WAKE_MODE_REMAP
  assert(gWakeModeGeneration==modeSerial+1);
#endif
  assert(rebuild(f,desk(newId))==((modesOn&&phase==0)?newId:bootId));
  assert(f.switches==1);
 }
 // A flip is not an HPD. The mode decision and audio decision remain independent.
 for(unsigned variant=0;variant<7;variant++){
  NVRMNVDAFramebuffer f;init(f);auto oldKicks=kicks,oldSerial=gDpmsHpdGeneration;
  if(variant==5)audioOverride=0;
  if(variant==6)audioOverride=1;
  const auto before=f.audioRefreshes;
  assert(f.setHeadPower(false));
  if(variant==0)f.flipEvent=NVKMS_EVENT_TYPE_FLIP_OCCURRED;
  if(variant==1)++f.fAudioCodec[2];
  if(variant==2)++gDpmsHpdGeneration; // isolate the W1 guard
#if NVRMFB_WAKE_MODE_REMAP
  if(variant==3)++gWakeModeGeneration; // isolate the W2 guard
#endif
  if(variant==4)++f.fDdcSinkGeneration;
  assert(f.setHeadPower(true));
  const bool refresh=(audioOn&&(variant==0||variant==3))||variant==6;
  assert(f.audioRefreshes==before+refresh&&f.publishesAudio==!refresh);
  assert(oldKicks==kicks&&gDpmsHpdGeneration==oldSerial+(variant==2));
  assert(rebuild(f,desk(newId))==((modesOn&&variant!=3&&variant!=4)?newId:bootId));
  audioOverride=-1;
 }
 // Identical IDs and repeated wakes do not extend the original 5 s window.
 for(unsigned delta:{4999u,5000u,5001u}){
  NVRMNVDAFramebuffer f;init(f);
  unsigned refresh=f.audioRefreshes;
  wake(f);tick+=2500;assert(f.setHeadPower(true));
  assert(f.audioRefreshes==refresh+audioOn&&f.publishesAudio==!audioOn);
  assert(rebuild(f,desk(oldId))==oldId);
  tick+=delta-2500;
  assert(rebuild(f,desk(newId))==((modesOn&&delta<5000)?newId:bootId));
  assert(f.switches==1);
 }
 printf("PASS: W1=%d W2=%d, 14 HPD cases, 7 independent guards, 3 deadline boundaries, real snapshot/EDID/refresh/callback methods\n",audioOn,modesOn);
}
static void testWake(){
 testCombined();
 testSequence();
#if NVRMFB_WAKE_MODE_REMAP
 unsigned rejected=0;
 for(unsigned i=0;i<30;i++){
  NVRMNVDAFramebuffer f;init(f);auto d=desk(newId);
  if(i==0){} // no DPMS
  else if(i==1){f.sleepOK=false;assert(!f.setHeadPower(false));assert(f.setHeadPower(true));}
  else if(i==2){f.flipOK=false;assert(f.setHeadPower(false));assert(!f.setHeadPower(true));}
  else if(i==3){noDPMS=true;wake(f);noDPMS=false;}
  else if(i==4){assert(f.setHeadPower(false));++f.fDdcSinkGeneration;assert(f.setHeadPower(true));}
  else if(i==5){assert(f.setHeadPower(false));f.fSysSlept=true;assert(f.setHeadPower(true));f.fSysSlept=false;}
  else if(i==6){f.gpuReady=false;assert(f.setHeadPower(false));f.gpuReady=true;assert(f.setHeadPower(true));}
  else if(i==28){assert(f.setHeadPower(false));++gWakeModeGeneration;assert(f.setHeadPower(true));}
  else wake(f);
  switch(i){
   case 7: tick+=5000;break;
   case 8: f.fEdidSwapped=true;break;
   case 9: f.fDpyLost=true;break;
   case 10: f.fEdidSize=0;break;
   case 11: f.fMode.timings.refreshRate=99999;break;
   case 12: ++d.horizontalScaled;break;
   case 13: ++d.verticalScaled;break;
   case 14: ++d.pixelClock;break;
   case 15: ++d.horizontalSyncOffset;break;
   case 16: d.verticalSyncConfig^=1;break;
   case 17: ++d.horizontalBlanking;break;
   case 18: d.dynamicRange=kIODynamicRangeHDR10;break;
   case 19: d.scalerFlags=kIOScaleRotate180;break;
   case 20: d.bitsPerColorComponent=10;break;
   case 21: f.fModeDepth=1;break;
   case 22: f.fPowerOn=false;break;
   case 23: f.fStopping=1;break;
   case 24: ++f.fDdcSinkGeneration;break;
   case 25: ++f.fRasterH;break;
   case 26: f.fCurTransform=kIOScaleRotate180;break;
   case 27: f.fHeadSlept=true;break;
   case 29: ++gWakeModeGeneration;break;
  }
  assert(rebuild(f,d)==bootId);++rejected;
 }
 for(unsigned kind=0;kind<3;++kind){
  NVRMNVDAFramebuffer f;init(f);wake(f);OSArray rows;
  rows.values.emplace_back(desk(newId));
  if(kind==0)rows.values.emplace_back(desk(midId));
  if(kind==1)rows.values.emplace_back(timing(2560,1440,75,0,newId));
  if(kind==2)rows.values.emplace_back(timing(2560,1440,75,0,oldId));
  assert(f.setDetailedTimings(&rows)==0);
  if(kind<2){assert((unsigned)f.fCurId==bootId);++rejected;}
  else{stableCurrent(f,newId);assert(f.setDisplayMode(oldId,0)==0&&f.fMode.timings.refreshRate==75000);}
 }
 // Full 224 + 32 table, independently changing a second head, with no alias slots.
 NVRMNVDAFramebuffer f,b;init(f);init(b);wake(f);OSArray packed;
 for(unsigned i=0;i<223;i++)packed.values.emplace_back(timing(1920,1080,60,0,0x80010000+i));
 packed.values.emplace_back(desk(newId));
 for(unsigned i=0;i<30;i++)f.extraTimings.push_back(timing(1920,1080,60,0,0x10100+i));
 assert(f.setDetailedTimings(&packed)==0&&f.fNDT==256);stableCurrent(f,newId);
 assert(rebuild(b,desk(newId))==bootId);
 // Wake retries, active native rather than scaled, and non-100 Hz.
 NVRMNVDAFramebuffer retry;init(retry);retry.flipOK=false;
 assert(retry.setHeadPower(false)&&!retry.setHeadPower(true));
 retry.flipOK=true;assert(retry.setHeadPower(true)&&rebuild(retry,desk(newId))==newId);
 for(unsigned i=0;i<2;i++){
  NVRMNVDAFramebuffer native;init(native);auto d=desk(oldId);
  if(i==0){d.horizontalScaled=0;d.verticalScaled=0;}else d.pixelClock=299880000;
  native.fCurId=1;adopt(native,d);wake(native);d.detailedTimingModeID=newId;
  assert(rebuild(native,d)==bootId);++rejected;
 }
 printf("PASS: opt-in DPMS renumber 7025 -> 2025 -> 3025, 34 guarded cases, accepted retry, full list, two heads, user 75 Hz and 100 Hz respected (%u negatives)\n",rejected);
#else
 puts("PASS: default off reproduces the boot mode report");
#endif
}
'''
for audio_flag, mode_flag in [(1,1),(0,0),(1,0),(0,1)]:
    run('#define NVRMFB_DPMS_AUDIO_DEFAULT %d\n#define NVRMFB_WAKE_MODE_REMAP %d\n' %
        (audio_flag,mode_flag)+fixture+checks)
