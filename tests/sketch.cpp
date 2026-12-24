#include "../firmware/Tentacle/Tentacle.ino"
int main(){
    setup();
    while(nowMs<6500) {
        loop();
        if(nowMs<1050) assert(!centered);
        if(nowMs==2600) assert(arm::length(position)>.999f);
        if(nowMs==4300) assert(arm::length(position)==0);
        if(nowMs==4900) assert(!ready);
    }
    assert(ready && centered && Wire.blocks>500);
}
