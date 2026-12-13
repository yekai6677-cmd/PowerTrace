#include "../firmware/detector.h"
#include "../firmware/pulse.h"
// Execute the same state transitions used by both firmwares, with ideal inputs.
__attribute__((export_name("selftest"))) int selftest(void){
    unsigned now=0;
    for(unsigned key=2;key<=4;key++){
        unsigned count=0;
        for(unsigned i=0;i<31000;i++){
            unsigned bits=pulse(i==0?key:0,0,++now);
            if(bits)count++;
            if((bits&192)==192)return 1;
        }
        if(count!=(key==2?50:key==3?200:30000))return 2;
    }
    for(unsigned i=0;i<35000;i++)if(!pulse(i==0?4:0,1,++now))return 3;
    if(pulse(1,0,++now))return 4;
    Detector d={0};
    for(int i=0;i<500;i++)if(advance(&d,0,4500))return 5;
    for(int i=0;i<250;i++)if(advance(&d,4988,4500))return 6;
    for(int i=0;i<2;i++)advance(&d,4170,4500);
    for(int i=0;i<1000;i++)if(advance(&d,4988,4500))return 7;
    unsigned events=0,starts=0,low=0,start=0;
    for(unsigned i=0;i<2100000;i++){
        unsigned bits=pulse(i==0?5:0,0,++now);
        if(bits)low++;
        else if(low){
            if(low!=50&&low!=200)return 8;
            low=0;
        }
        int act=advance(&d,(bits&64)?4173:(bits&128)?3328:4988,4500);
        if(act==1){start=i;starts++;}
        if(act==2){
            if(i-start!=799)return 9;
            events++;
            d=(Detector){0};
        }
    }
    return events==100&&starts==100?0:10;
}
