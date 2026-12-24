#include "../firmware/Tentacle/Motion.h"
#include <assert.h>
#include <stdio.h>
using namespace arm;
int main() {
  assert(configOK());
  Center c;
  for(int i=0;i<100;i++) assert(!c.sample(4095,0));
  for(int i=0;i<49;i++) assert(!c.sample(1900,1900));
  assert(c.sample(1900,1900) && c.x==1900 && c.y==1900);
  assert(length(target(1925,1800,1900,1900))==0);
  assert(target(4095,1900,1900,1900).x>0.999f);
  assert(target(1900,0,1900,1900).y<-.999f);
  Vec p = {0,0};
  for(int x=0;x<=4095;x+=13) for(int y=0;y<=4095;y+=13) {
    Vec t=target(x,y,1900,1900), q=advance(p,t,0.01f);
    assert(length(t)<=1.00001f && length(q)<=1.00001f);
    assert(length({q.x-p.x,q.y-p.y})*TRAVEL_DEG<0.951f);
    p=q;
    Pose s=pose(t);
    for(int i=0;i<4;i++) {
      assert(s.degrees[i]>=0 && s.degrees[i]<=270);
      assert(s.ticks[i]>=120 && s.ticks[i]<495);
    }
    for(int j=0;j<4;j+=2) {
      float a=(s.degrees[j]-(MID_US[j]-500)*0.135f)*WIND[j];
      float b=(s.degrees[j+1]-(MID_US[j+1]-500)*0.135f)*WIND[j+1];
      assert(fabsf(a+b)<0.0001f);
    }
    assert(fabsf(length(s.bend)*GUIDE_MM-length(t)*TRAVEL_DEG*RAD*DRUM_MM)<.001f);
  }
  for(int n=0;n<200;n++) p=advance(p,{0,0},.01f);
  assert(length(p)==0);
  puts("PASS: 99856 ADC pairs, limits, synchrony, bend, return, boot interlock");
}
