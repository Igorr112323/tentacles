#include <Arduino.h>
#include <Wire.h>
#include "Motion.h"
#include "Commands.h"

// Set to 0 for a bench without a wired joystick.
#ifndef TENTACLE_JOYSTICK
#define TENTACLE_JOYSTICK 1
#endif

constexpr uint8_t PCA = 0x40;
constexpr int VRX = 34, VRY = 35;
arm::Center center;
arm::Remote remote;
arm::Vec position = {0,0};
arm::Pose state = arm::pose(position);
bool ready = false, centered = false;
uint32_t lastStep, lastReport, lastTry;

bool regWrite(uint8_t reg, uint8_t value) {
  Wire.beginTransmission(PCA);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

bool sendPWM(const arm::Pose &p) {
  // MODE2.OCH=0: latch all four channels on the same I2C STOP.
  Wire.beginTransmission(PCA);
  Wire.write(0x06);
  for (int i=0; i<4; ++i) {
    Wire.write(0); Wire.write(0);
    Wire.write(uint8_t(p.ticks[i]));
    Wire.write(uint8_t(p.ticks[i] >> 8));
  }
  return Wire.endTransmission() == 0;
}

bool initPCA() {
  position = {0,0};
  state = arm::pose(position);
  if (!regWrite(0x00,0x30) || !regWrite(0xFE,arm::DIVISOR-1) ||
      !regWrite(0x01,0x04) || !sendPWM(state) || !regWrite(0x00,0x20)) return false;
  delay(1);
  return regWrite(0x00,0xA0) && sendPWM(state);
}

int sampleADC(int pin) {
  analogRead(pin);
  int sum = 0;
  for (int i=0; i<8; ++i) sum += analogRead(pin);
  return (sum+4)/8;
}

void report() {
  char data[112];
  char status = !arm::configOK() ? 'C' : !ready ? 'E' : remote.active ? 'P' :
                !TENTACLE_JOYSTICK ? 'B' : centered ? 'R' : 'W';
  int n = snprintf(data, sizeof(data),
    "T2,%c,%.4f,%.4f,%.2f,%.2f,%.2f,%.2f,%.5f,%.5f,%.2f",
    status, state.stick.x, state.stick.y,
    state.degrees[0], state.degrees[1], state.degrees[2], state.degrees[3],
    state.bend.x, state.bend.y, arm::GUIDE_MM);
  if (n <= 0 || n+5 >= int(sizeof(data))) return;
  uint8_t check = 0;
  for (int i=0; i<n; ++i) check ^= data[i];
  snprintf(data+n, sizeof(data)-n, "*%02X\n", unsigned(check));
  if (Serial.availableForWrite() >= n+4)
    Serial.write(reinterpret_cast<const uint8_t*>(data), n+4);
}

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);
  Wire.begin(13, 14);
  Wire.setTimeOut(20);
  ready = arm::configOK() && initPCA();
  lastTry = lastStep = lastReport = millis();
}

void loop() {
  uint32_t now = millis();
  // A flood of input must not starve the motion controller.
  for (int i=0; i<64 && Serial.available()>0; ++i) {
    int byteIn=Serial.read();
    if (ready && byteIn>=0) remote.feed(char(byteIn),now);
  }
  remote.expire(now);
  if (remote.active) {
    centered=false;
    center=arm::Center();
  }
  if (!ready && now-lastTry >= 1000 && arm::configOK()) {
    lastTry = now;
    ready = initPCA();
  }
  if (ready && now-lastStep >= 10) {
    float dt = fminf((now-lastStep)*0.001f, 0.03f);
    lastStep = now;
    arm::Vec goal = {0,0};
    if (remote.active) {
      goal=remote.goal;
    } else if (TENTACLE_JOYSTICK) {
      int x=sampleADC(VRX), y=sampleADC(VRY);
      if (!centered) centered=center.sample(x,y);
      if (centered) goal=arm::target(x,y,center.x,center.y);
    }
    position=arm::advance(position,goal,dt);
    state = arm::pose(position);
    if (!sendPWM(state)) {
      remote.reset();
      ready = centered = false;
      center = arm::Center();
      lastTry = now;
    }
  }
  if (now-lastReport >= 40) {
    lastReport = now;
    report();
  }
  delay(1);
}
