#pragma once
#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define ADC_11db 3
uint32_t nowMs=0;
uint32_t millis(){return nowMs;}
void delay(int t){nowMs+=t;}
void analogReadResolution(int n){ assert(n==12); }
void analogSetAttenuation(int){}
int analogRead(int pin){
    assert(pin==34 || pin==35);
    if(nowMs<600) return 4095;
    if(nowMs<1300 || nowMs>3000) return 1900;
    return pin==34 ? 4095 : 0;
}
struct UART {
    const char *input="";
    int available(){return *input!=0;}
    int read(){return *input ? *input++ : -1;}
    uint32_t last=0;
    void begin(int n){assert(n==115200);}
    int availableForWrite(){return 127;}
    void write(const uint8_t *p,int n){
        assert(!last || (nowMs-last>=30 && nowMs-last<=50));
        last=nowMs;
        fwrite(p,1,n,stdout);
    }
} Serial;
