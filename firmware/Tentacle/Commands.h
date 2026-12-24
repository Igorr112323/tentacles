#pragma once
#include "Motion.h"
#include <string.h>

namespace arm {
// Fixed-width XY,+0000,-1000*HH LF. CRC-8/ATM, polynomial 0x07.
inline uint8_t crc8(const char *s, int n) {
  uint8_t crc=0;
  while (n--) {
    crc ^= uint8_t(*s++);
    for (int i=0; i<8; ++i)
      crc = uint8_t((crc << 1) ^ ((crc & 0x80) ? 7 : 0));
  }
  return crc;
}
struct Remote {
  static constexpr uint32_t TIMEOUT_MS = 250;
  Vec goal = {0,0};
  bool active = false;
  uint32_t last = 0;
  char line[18];
  uint8_t used = 0;
  bool discard = false;

  void reset() {
    active = discard = false;
    used = 0;
    goal = {0,0};
  }
  static bool component(const char *s, float &out) {
    if (*s!='+' && *s!='-') return false;
    int v=0;
    for (int i=1; i<=4; ++i) {
      if (s[i]<'0' || s[i]>'9') return false;
      v = 10*v + s[i]-'0';
    }
    if (v>1000) return false;
    out = v * (*s=='-' ? -.001f : .001f);
    return true;
  }
  void feed(char c, uint32_t now) {
    if (c!='\n') {
      if (used<sizeof(line)) line[used++]=c;
      else discard=true;
      return;
    }
    int n=used;
    used=0;
    if (discard) { discard=false; return; }
    if (n && line[n-1]=='\r') --n;
    if (n==4 && !memcmp(line,"STOP",4)) { reset(); return; }
    if (n!=17 || memcmp(line,"XY,",3) || line[8]!=',' || line[14]!='*') return;
    const char *hex="0123456789ABCDEF";
    uint8_t check=crc8(line,14);
    if (line[15]!=hex[check>>4] || line[16]!=hex[check&15]) return;
    Vec v;
    if (!component(line+3,v.x) || !component(line+9,v.y)) return;
    goal=scale(v,1.0f/fmaxf(1.0f,length(v)));
    last=now;
    active=true;
  }
  void expire(uint32_t now) {
    if (active && uint32_t(now-last)>=TIMEOUT_MS) reset();
  }
};
}
