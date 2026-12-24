#pragma once
struct I2C {
    uint8_t data[17];
    int len=0,blocks=0;
    void begin(int x,int y,int speed){assert(x==21 && y==22 && speed==100000);}
    void setTimeOut(int){}
    void beginTransmission(int addr){assert(addr==0x40);len=0;}
    void write(uint8_t v){assert(len<17);data[len++]=v;}
    int endTransmission(){
        if(nowMs>=4500 && nowMs<4800) return 2;
        if(data[0]==6) {
            assert(len==17);
            ++blocks;
            for(int i=1;i<17;i+=4){
                int t=data[i+2]+256*data[i+3];
                assert(!data[i] && !data[i+1] && t>=120 && t<=495);
            }
        } else assert(len==2);
        return 0;
    }
} Wire;
