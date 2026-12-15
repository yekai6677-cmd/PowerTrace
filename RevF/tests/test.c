/* Compile the real candidate against the host shim. Each call supplies one
 * completed DMA pair. There is no real time between calls. */
#include "../App/app.c"
static void clear_uart(void){ len=0; uart[0]=0; }
static void feed(unsigned count, unsigned raw){
    while(count--){
        assert(active);
        unsigned i=(FRAMES*2-dma_left)%(FRAMES*2);
        ring[i]=raw; ring[i+1]=1440;
        dma_left=dma_left==2?FRAMES*2:dma_left-2;
        App_Run();
    }
}
static void pulse(unsigned points){
    feed(1200,1440);
    feed(points,960);
    feed(800-points,1440);
}
/* A skipped tick represents a PAUSED timer. Model two assumed service
 * budgets on the same synthetic 200 ms timeline. No real SPI delays. */
static unsigned timed(unsigned skip){
    unsigned first = latest, idle = 0;
    start_capture();
    for(unsigned t=0;t<100000u;t++){
        if(idle){ --idle; continue; }
        unsigned prev=latest;
        unsigned phase=t%2000u;
        feed(1,phase>=500u && phase<550u?960:1440);
        if(latest!=prev) idle=skip;
    }
    return latest-first;
}
int main(void){
    memset(nor,255,sizeof nor);
    App_Init();
    assert(storage && mode=='d' && active);
    assert(~crc_update(~0u,(const uint8_t*)"123456789",9)==0xcbf43926u);
    pulse(1); pulse(2); assert(latest==0);
    clear_uart(); pulse(3);
    assert(latest==1 && strstr(uart,"SAVED,1,") && strstr(uart,",300\n"));
    command('b');
    unsigned before=screens;
    for(unsigned k=0;k<50;k++){
        clear_uart(); pulse((k&1)?200:50);
        assert(latest==k+2 && storage && len<45 && !strncmp(uart,"SAVED,",6));
    }
    assert(!erases && screens==before);
    printf("50 synthetic events; final summary bytes=%u\n",len);
    latest=cursor=0; journal_open(); assert(latest==51);
    clear_uart(); command('r');
    assert(strstr(uart,"END,"));
    printf("last PT1 bytes=%u\n",len);
    FILE *fp=fopen("sample.pt1","wb"); assert(fp);
    assert(fwrite(uart,1,len,fp)==len); fclose(fp);
    clear_uart(); command('<'); assert(strstr(uart,"PT1,50,") && strstr(uart,"END,"));
    uint8_t *p=nor+sector(51);
    /* Swap the two channels in one frame. Sum stays the same. */
    uint8_t *q=p+DATA_START+PRE*4;
    uint8_t temp[4]; memcpy(temp,q,4); memcpy(q,temp+2,2); memcpy(q+2,temp,2);
    clear_uart(); command('r'); assert(strstr(uart,"CORRUPT,"));
    memcpy(q,temp,4);
    p[12]^=1; clear_uart(); command('r'); assert(strstr(uart,"CORRUPT,")); p[12]^=1;
    memset(p+20,255,12); /* legacy PT1 */
    clear_uart(); command('r'); assert(strstr(uart,"END,"));
    nor[sector(52)+3900]=0; /* torn data with an erased header */
    clear_uart(); pulse(800); assert(erases==1 && strstr(uart,"80000+"));
    command('l'); clear_uart(); pulse(50);
    assert(strstr(uart,"PT1,53,") && strstr(uart,"END,"));
    command('d'); clear_uart(); command('s'); assert(strstr(uart,"STAT,d,53,"));
    dma_error=1; App_Run(); assert(overruns==1 && active);
    command('b');
    clear_uart();
    unsigned fast=timed(600), slow=timed(1300);
    printf("200 ms model, 50 inputs: assumed stop 60 ms -> %u; 130 ms -> %u\n",fast,slow);
    assert(fast==50 && slow==25);
    fail=1; clear_uart(); pulse(50);
    assert(!storage && strstr(uart,"PT RAM ONLY") && strstr(uart,"PT1,129,") && strstr(uart,"END,"));
    puts("OK: trigger, modes, reread, legacy, CRC, erase, clipping, overrun, RAM fallback");
}
