#pragma once
#include <math.h>
#include <stdint.h>

namespace arm {
// Mechanical calibration. Channel order: left, right, forward, back.
constexpr float DRUM_MM = 12.0f;        // radius to cable centre, single layer
constexpr float GUIDE_MM = 20.0f;       // from backbone axis to cable
constexpr float TRAVEL_DEG = 30.0f;     // start small, verify with cables detached
constexpr int WIND[4] = {1, 1, 1, 1};   // +1 if increasing pulse winds in
constexpr float MID_US[4] = {1500, 1500, 1500, 1500};
constexpr int X_SIGN = 1, Y_SIGN = 1;   // positive = right, forward
constexpr int REST_X = 1900, REST_Y = 1900;
constexpr float DEAD = 0.105f;
constexpr float RAD = 0.01745329252f;
constexpr int PWM_CLOCK = 25000000;     // use measured oscillator if available
constexpr int DIVISOR = (PWM_CLOCK + 102400) / 204800;
static_assert(TRAVEL_DEG > 0 && TRAVEL_DEG <= 110, "Travel out of range");
static_assert(DRUM_MM > 0 && GUIDE_MM > 0 && GUIDE_MM <= 80, "Check radii");
static_assert(TRAVEL_DEG * RAD * DRUM_MM / GUIDE_MM < 3.14f, "Excess bend");

struct Vec { float x, y; };
struct Pose {
  Vec stick, bend;
  float degrees[4];
  uint16_t ticks[4];
};
inline float length(Vec p) { return sqrtf(p.x*p.x + p.y*p.y); }
inline Vec scale(Vec p, float f) { return {p.x*f, p.y*f}; }
inline float axis(int v, int center) {
  return float(v-center) / (v < center ? center : 4095-center);
}
inline Vec target(int x, int y, int cx, int cy) {
  Vec v = {X_SIGN*axis(x,cx), Y_SIGN*axis(y,cy)};
  float r = length(v);
  if (r <= DEAD) return {0,0};
  return scale(v, (fminf(r,1)-DEAD)/((1-DEAD)*r));
}
inline Vec advance(Vec p, Vec goal, float dt) {
  Vec delta = {goal.x-p.x, goal.y-p.y};
  float d = length(delta);
  if (d < 0.0005f) return goal;
  float fraction = fminf(1-expf(-dt/0.115f), 95.0f*dt/(TRAVEL_DEG*d));
  return {p.x + fraction*delta.x, p.y + fraction*delta.y};
}
inline Pose pose(Vec v) {
  Pose out = {};
  out.stick = v;
  float offset[4] = {-v.x, v.x, v.y, -v.y};
  for (int i=0; i<4; ++i) {
    float delta = WIND[i]*offset[i]*TRAVEL_DEG;
    float pulse = MID_US[i] + delta*(2000.0f/270.0f);
    pulse = fmaxf(600, fminf(2400, pulse));
    out.ticks[i] = (uint16_t)lroundf(pulse * (PWM_CLOCK/1000000.0f) / DIVISOR);
    out.degrees[i] = (pulse-500)*270.0f/2000.0f;
  }
  // Differential cable shortening divided by distance between opposite guides.
  out.bend = scale(v, TRAVEL_DEG*RAD*DRUM_MM/GUIDE_MM);
  return out;
}
inline bool configOK() {
  for (int i=0; i<4; ++i) {
    if ((WIND[i]!=1 && WIND[i]!=-1) ||
        fabsf(MID_US[i]-1500)+TRAVEL_DEG*2000/270 > 900) return false;
  }
  return true;
}
struct Center {
  int x=0, y=0, count=0;
  bool sample(int a, int b) {
    if (a<REST_X-450 || a>REST_X+450 || b<REST_Y-450 || b>REST_Y+450 ||
        (count && (fabsf(float(a-x/count))>90 || fabsf(float(b-y/count))>90))) {
      x=y=count=0;
      return false;
    }
    x+=a; y+=b;
    if (++count < 50) return false;
    x/=count; y/=count;
    return true;
  }
};
} // namespace arm

