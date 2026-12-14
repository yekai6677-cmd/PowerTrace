static unsigned rnd=0xa2b99d71;
static unsigned active,remaining,gap,repeat;
static unsigned pulse(unsigned cmd,unsigned held,unsigned now){
    if(cmd){ active=remaining=gap=repeat=0; }
    if(cmd==5){repeat=100;rnd^=now;}
    if(remaining){
        if(--remaining==0){
            if(active==4 && held) remaining=1;
            else {active=0;gap=20000;}
        }
    }else if(gap)gap--;
    if(!gap&&!active&&repeat){
        --repeat;
        rnd^=rnd<<13;rnd^=rnd>>17;rnd^=rnd<<5;
        cmd=2+(rnd&1);
    }
    if(cmd>=2&&cmd<=4){
        active=cmd;
        remaining=cmd==2?50:cmd==3?200:30000;
    }
    unsigned bits=active?((active==3?128u:64u)|32u):0;
    return bits;
}

