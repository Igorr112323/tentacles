#include "../firmware/Tentacle/Tentacle.ino"
// Replay a 1 ms clock. The Python app supplies a real encoded XY command.
int main(int argc, char **argv) {
    assert(argc==2);
    char frame[32];
    snprintf(frame,sizeof(frame),"%s\n",argv[1]);
    assert(strlen(frame)==18);
    arm::Remote parser;
    for (int i=0;i<18;i++) parser.feed(frame[i],0xfffffff0u);
    assert(parser.active);
    parser.expire(233);
    assert(parser.active);
    parser.expire(234);
    assert(!parser.active);
    setup();
    while(nowMs<4300){
        if (nowMs<1300 && nowMs%40==0) Serial.input=frame;
        if (nowMs==1300) Serial.input="XY,+1000,+0000*XX\n";
        if (nowMs==1340) Serial.input="bad data that overflows the buffer and is ignored\n";
        if (nowMs==3100) Serial.input=frame;
        if (nowMs==3150) Serial.input="STOP\n";
        loop();
        if (nowMs==500) {
            assert(!centered && remote.active);
            assert(position.x>.48f && position.y<-.24f);
            assert(state.degrees[0]<121 && state.degrees[1]>149);
            assert(state.degrees[2]<128 && state.degrees[3]>142);
        }
        if (nowMs==1530) assert(remote.active);
        if (nowMs==1531) assert(!remote.active);
        if (nowMs==2600) assert(!centered && arm::length(position)==0);
        if (nowMs==3140) assert(remote.active);
        if (nowMs==3151) assert(!remote.active);
    }
    assert(ready && centered==bool(TENTACLE_JOYSTICK));
}
