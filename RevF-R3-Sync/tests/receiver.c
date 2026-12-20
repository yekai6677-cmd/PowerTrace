/* Exercise only pins, completed DMA pairs, external NOR and serial bytes. */
#include "../U4/app.c"

enum { HIGH=1440, LOW=960 };
static void idle(void){
    for(unsigned i=0;i<200;i++) App_Run();
}
static void clear_uart(void){
    len=0;
    uart[0]=0;
}
static void command_byte(uint8_t key){
    idle();
    clear_uart();
    rx=key;
    App_Run();
    idle();
    assert(active && !rx);
}
static void feed(unsigned n,unsigned a,unsigned b){
    while(n--){
        assert(active);
        unsigned i=2048-dma_left;
        dma[i]=a;
        dma[i+1]=b;
        dma_left=dma_left==2 ? 2048 : dma_left-2;
        ++time100;
        App_Run();
        App_Run();
    }
}
static void receiver(void){
    feed(200,HIGH,HIGH);
    command_byte('y');
    assert(!strcmp(uart,"SYNC,1,0,0,0,0,0,0\n"));
    set_level(0);
    feed(50,HIGH,HIGH);
    command_byte('y');
    assert(!strcmp(uart,"SYNC,0,1,0,0,0,0,0\n") && !stopped);
    command_byte('q');
    assert(strstr(uart,"R21,1,1,0,"));
    set_level(1);
    inject_on_stop=1;
    command_byte('v');
    command_byte('y');
    assert(!strcmp(uart,"SYNC,1,2,1,0,0,0,0\n") && stopped==1);
    puts("PASS U4: y leaves ADC armed, level and stopped edge counted without a waveform");
}
void source_boot(void);
unsigned source_step(unsigned pressed);
static void pair(void){
    source_boot();
    /* K2, then a one-frame fixture delay from SYNC to the synthetic dip. */
    unsigned last=0;
    clear_uart();
    for(unsigned i=0;i<1400;i++){
        unsigned pins=source_step(i>=100 && i<350 ? 2u : 0u);
        set_level(!pins);
        feed(1,last ? LOW : HIGH,last ? LOW : HIGH);
        last=pins;
    }
    idle();
    assert(strstr(uart,"SAVED,1,3327,3327,5000,1\nPAIR,1,1,1\n"));
    command_byte('y');
    assert(!strcmp(uart,"SYNC,1,1,0,1,1,1,1\n"));
    puts("PASS pair: K2 maps to event 1 and edge 1 with one synthetic frame delay");

    /* CH1 glitch cancels, CH2 wins. A later edge during the same window
       cannot overwrite the first one or create its own record. */
    command_byte('a');
    feed(1023,HIGH,HIGH);
    set_level(0);
    feed(2,LOW,HIGH);
    feed(3,HIGH,LOW);
    set_level(1);
    set_level(0);
    feed(197,HIGH,LOW);
    set_level(1);
    inject_on_stop=1;
    feed(600,HIGH,HIGH);
    idle();
    assert(strstr(uart,"SAVED,2,4990,3327,20000,2\nPAIR,2,2,2\n"));
    command_byte('y');
    assert(!strcmp(uart,"SYNC,1,4,1,2,2,2,2\n"));

    /* A held-low marker left over by exactly one lap must not pair. */
    feed(200,HIGH,HIGH);
    set_level(0);
    feed(1024,HIGH,HIGH);
    feed(50,LOW,HIGH);
    set_level(1);
    feed(750,HIGH,HIGH);
    idle();
    assert(strstr(uart,"SAVED,3,") && !strstr(uart,"PAIR,"));
    command_byte('y');
    assert(!strcmp(uart,"SYNC,1,5,1,2,3,0,0\n"));
    puts("PASS pair: CH2, cancelled glitch, DMA wrap, later, stopped and stale edges");
}
/* Ideal lockstep except for one deliberate interval with no ADC response.
 * No attempt to model the real relative clocks, flash time or analog path. */
static void burst(void){
    source_boot();
    unsigned count=0, last=0;
    for(unsigned i=0;i<2050000;i++){
        unsigned pins=source_step(i>=300 && i<550 ? 16u : 0u);
        if(pins && !last) ++count;
        set_level(!pins);
        unsigned value=pins && count!=43 ? LOW : HIGH;
        feed(1,value,value);
        last=pins;
    }
    idle();
    assert(count==100);
    assert(strstr(uart,"PAIR,42,42,0\n"));
    assert(strstr(uart,"PAIR,43,44,0\n"));
    assert(strstr(uart,"PAIR,99,100,0\n"));
    command_byte('y');
    assert(!strcmp(uart,"SYNC,1,100,0,99,99,100,0\n"));
    puts("PASS K5 synthetic: 100 edges, ADC dip 43 deliberately absent, event 99 paired with edge 100");
}
static void reboot(void){
    FILE *fp=fopen("slots.bin","rb");
    assert(fp && fread(nor,4096,4,fp)==4);
    fclose(fp);
    App_Init();
    command_byte('r');
    assert(strstr(uart,"TRIG,3,1\nPT1,") && strstr(uart,"END,") && !strstr(uart,"PAIR,"));
    command_byte('<');
    assert(strstr(uart,"TRIG,2,2\nPT1,") && strstr(uart,"END,") && strstr(uart,"\nPAIR,2,2,2\n"));
    command_byte('<');
    assert(strstr(uart,"TRIG,1,1\nPT1,") && strstr(uart,"END,") && strstr(uart,"\nPAIR,1,1,1\n"));
    command_byte('y');
    assert(!strcmp(uart,"SYNC,1,0,0,0,0,0,0\n"));
    puts("PASS reboot: paired CH1/CH2 and plain CH1 history, no counts carried across restart");
    /* Fake a bit flip in the emulated NOR; edge 2 becomes plausible edge 3. */
    nor[8192+4032]^=1;
    command_byte('r');
    command_byte('<');
    assert(strstr(uart,"CORRUPT,") && !strstr(uart,"PAIR,") && !strstr(uart,"END,"));
    clear_uart();
    feed(200,HIGH,HIGH);
    fail=1;
    set_level(0);
    feed(50,LOW,HIGH);
    set_level(1);
    feed(750,HIGH,HIGH);
    assert(strstr(uart,"PT RAM ONLY\n") && strstr(uart,"END,") && strstr(uart,"PAIR,4,1,0\n"));
    puts("PASS storage: damaged marker rejected, failed write sends live RAM pair");
}
static void old_records(void){
    FILE *fp=fopen("nor.bin","rb");
    assert(fp && fread(nor,1,sizeof nor,fp)==sizeof nor);
    fclose(fp);
    App_Init();
    command_byte('r');
    assert(strstr(uart,"TRIG,2,1\nPT1,") && strstr(uart,"END,") && !strstr(uart,"PAIR,"));
    command_byte('<');
    assert(strstr(uart,"TRIG,1,2\nPT1,") && strstr(uart,"END,") && !strstr(uart,"PAIR,"));
    puts("PASS compatibility: real R2.1.1 host program wrote both prior formats");
}
int main(int argc, char **argv){
    memset(nor,255,sizeof nor);
    assert(argc==2);
    if(!strcmp(argv[1],"old")){
        old_records();
        return 0;
    }
    if(!strcmp(argv[1],"reboot")){
        reboot();
        return 0;
    }
    App_Init();
    if(!strcmp(argv[1],"receiver")) receiver();
    else if(!strcmp(argv[1],"burst")) burst();
    else {
        pair();
        FILE *fp=fopen("slots.bin","wb");
        assert(fp && fwrite(nor,4096,4,fp)==4);
        fclose(fp);
    }
}
