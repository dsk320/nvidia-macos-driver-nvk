#!/usr/bin/env python3
"""Exercise the fork's actual timing/flags code using its original host fixture."""
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve()
p=root/'tools/rotation/native_modes_test.py'
sys.path.insert(0,str(p.parent))
text=p.read_text()
needle='int main(){'
assert text.count(needle)==1
extra=r'''
 for(unsigned rate: {60u,100u}) for(bool rotation: {false,true}){
  NVRMNVDAFramebuffer f;
  f.fRotationEnabled=rotation;f.fBootW=2560;f.fBootH=1440;
  auto native=timing(2560,1440,rate,0,0x9123),scaled=native;
  scaled.horizontalScaled=4352; scaled.verticalScaled=2448;scaled.detailedTimingModeID=0x9124;
  f.fNDT=2;f.fDT[0]=native;f.fDT[1]=scaled;
  for(unsigned i=0;i<49;++i){
   const bool hi=(i&1)!=0;
   auto &d=f.fDT[hi?1:0];
   assert(f.validateDetailedTiming(&d,sizeof d)==0);
   const auto id=d.detailedTimingModeID;
   assert(f.setDisplayMode(id,0)==0);
   assert(f.fRasterW==2560 && f.fRasterH==1440);
   assert(f.fW==((hi&&!rotation)?4352u:2560u) && f.fH==((hi&&!rotation)?2448u:1440u));
   IODisplayModeInformation mi{};
   assert(f.getInformationForDisplayMode(id,&mi)==0);
   assert(mi.refreshRate == (rate << 16));
   assert(bool(mi.flags&kDisplayModeValidForHiResFlag)==hi);
   assert(bool(mi.flags&kDisplayModeNotPresetFlag)==hi);
   assert(mi.nominalWidth==(hi?4352u:2560u) && mi.nominalHeight==(hi?2448u:1440u));
  }
  printf("PASS P360 %u Hz, 2560x1440 raster, native vs 4352x2448 (2176x1224 @2x), 24 round trips with correct HiRes flags, rotation path %u\n",rate,unsigned(rotation));
 }
'''
exec(compile(text.replace(needle,needle+extra),str(p),'exec'),{'__file__':str(p),'__name__':'__main__'})
