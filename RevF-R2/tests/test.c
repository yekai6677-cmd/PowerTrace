/* Drive the application through HAL. Each step supplies one completed DMA pair. */
#ifdef BASELINE_R1
#include "../../RevF/App/app.c"
#else
#include "../App/app.c"
#endif
enum {HIGH=1440, LOW=960};
static int poll_idle=1;
static void reset_line(void){ len=0; uart[0]=0; }
static void send_cmd(uint8_t cmd){
    reset_line();
    rx=cmd;
    App_Run();
    assert(!rx && active);
}
static void feed(unsigned count, unsigned a, unsigned b){
    while(count--){
        assert(active);
        unsigned i=2048-dma_left;
        dma[i]=a; dma[i+1]=b;
        dma_left=dma_left==2?2048:dma_left-2;
        App_Run();
        if(poll_idle) App_Run(); /* Poll once with no new DMA data. */
    }
}
static void pulse(unsigned mask, unsigned points){
    reset_line();
    feed(1200,HIGH,HIGH);
    feed(points,mask&1?LOW:HIGH,mask&2?LOW:HIGH);
    feed(800-points,HIGH,HIGH);
}
static void save_bytes(const char *name,const void *data,unsigned n){
    FILE *fp=fopen(name,"wb");
    assert(fp && fwrite(data,1,n,fp)==n);
    fclose(fp);
}
int main(int argc,char **argv){
    if(argc==2){
        FILE *fp=fopen(!strcmp(argv[1],"r1")?"r1.bin":"nor.bin","rb");
        assert(fp && fread(nor,1,sizeof nor,fp)==sizeof nor);
        fclose(fp);
        App_Init();
        send_cmd('r'); assert(strstr(uart,"TRIG,2,1\nPT1,2,") && strstr(uart,"END,"));
        if(!strcmp(argv[1],"r1")){
            puts("OK: R2 read R1 sector after reboot");
            return 0;
        }
        send_cmd('<'); assert(strstr(uart,"TRIG,1,2\nPT1,1,") && strstr(uart,"END,"));
        save_bytes("ch2.pt1",uart,len);
        printf("Cold read CH2: %u B including TRIG and PT1\n",len);
        return 0;
    }
    memset(nor,255,sizeof nor);
    App_Init();
    assert(active && strstr(uart,"PT READY"));
    pulse(2,50); assert(!len);
#ifdef BASELINE_R1
    send_cmd('b');
    pulse(1,50);
    stopped_reads=idle_reads=0;
    pulse(1,50);
    assert(strstr(uart,"SAVED,2,3327,4990,5000\n"));
    printf("R1 b: stopped NOR reads %u B, background %u B\n",stopped_reads,idle_reads);
    assert(stopped_reads==8128 && !idle_reads);
    save_bytes("r1.bin",nor,sizeof nor);
    return 0;
#endif
    send_cmd('?');
    feed(99,LOW,LOW);
    send_cmd('v'); assert(!strcmp(uart,"DCWAIT,99\n"));
    feed(1050,LOW,LOW);
    send_cmd('v'); assert(!strcmp(uart,"DC,100,3327,0,3327,0\n"));
    send_cmd('2');
    feed(980,LOW,LOW);
    feed(50,HIGH,LOW);
    feed(50,LOW,HIGH);
    send_cmd('v'); assert(!strcmp(uart,"DC,100,4159,1663,4159,1663\n"));
    feed(99,HIGH,LOW); feed(1,HIGH,LOW);
    send_cmd('v'); assert(!strcmp(uart,"DC,100,4990,0,3327,0\n"));
    puts("OK: DC low at startup, insufficient history, wrap, changing input and CH2 only");
    send_cmd('a');
    stopped_reads=idle_reads=0;
    pulse(2,50);
    printf("d: stopped NOR reads %u B, background %u B\n",stopped_reads,idle_reads);
    assert(stopped_reads==8128 && !idle_reads);
    assert(strstr(uart,"SAVED,1,4990,3327,5000,2\n"));
    assert(led_edges==2);
    puts("OK: default CH1 and opt-in CH2 event");
    send_cmd('1');
    send_cmd('r');
    assert(!strncmp(uart,"TRIG,1,2\nPT1,1,2,4500,10000,200,1000\n",37));
    assert(strstr(uart,"END,"));
    send_cmd('b');
    stopped_reads=idle_reads=0;
    pulse(1,50);
    printf("b: stopped NOR reads %u B, background %u B\n",stopped_reads,idle_reads);
    assert(strstr(uart,"SAVED,2,3327,4990,5000,1\n"));
    assert(idle_reads==4096 && stopped_reads==4032 && !erases);
    save_bytes("nor.bin",nor,sizeof nor);

    /* Reject a channel-tag flip and a sum-preserving payload swap. */
    uint8_t *p=nor+4096;
    p[23]^=1;
    send_cmd('<'); assert(strstr(uart,"CORRUPT,") && !strstr(uart,"END,"));
    p[23]^=1;
    uint8_t *q=p+32+200*4;
    uint8_t temp[4]; memcpy(temp,q,4); memcpy(q,temp+2,2); memcpy(q+2,temp,2);
    send_cmd('r'); send_cmd('<'); assert(strstr(uart,"CORRUPT,"));
    memcpy(q,temp,4);

    p=nor+8192;
    p[12]^=1; send_cmd('r'); assert(strstr(uart,"CORRUPT,")); p[12]^=1;
    memset(p+20,255,12);
    send_cmd('r'); assert(strstr(uart,"TRIG,2,1\n") && strstr(uart,"END,"));
    puts("OK: CRC, source, legacy sum");

    send_cmd('2'); assert(!strcmp(uart,"ARM,2\n"));
    pulse(1,50); assert(!len);
    pulse(2,1); pulse(2,2); assert(!len);
    pulse(2,3); assert(strstr(uart,"SAVED,3,4990,3327,300,2\n"));
    send_cmd('a'); assert(!strcmp(uart,"ARM,3\n"));
    pulse(3,800); assert(strstr(uart,"SAVED,4,3327,3327,80000+,1\n"));
    reset_line();
    feed(200,HIGH,HIGH);
    feed(2,LOW,HIGH); feed(50,HIGH,LOW); feed(750,HIGH,HIGH);
    assert(strstr(uart,"SAVED,5,4990,3327,5000,2\n"));
    puts("OK: CH2 only, glitches, tie, clipping, overlapping CH1 glitch");

    /* Dirty end of an otherwise empty slot. Never pre-erase. */
    nor[6*4096+4095]=0;
    feed(500,HIGH,HIGH); assert(!erases);
    pulse(2,50); assert(erases==1 && strstr(uart,"SAVED,6,"));
    send_cmd('s'); assert(strstr(uart,"STAT,b,6,0,0,0,1,3,0\n"));
    HAL_ADC_ErrorCallback(&hadc1);
    reset_line(); App_Run(); assert(strstr(uart,"OVERRUN") && active);
    send_cmd('s'); assert(strstr(uart,"STAT,b,6,0,0,1,1,3,0\n"));
    puts("OK: torn slot, no early erase, overrun");

    for(unsigned k=0;k<50;k++){
        pulse((k%2)+1,50);
        assert(strstr(uart,"SAVED,") && strstr(uart,k%2?",5000,2\n":",5000,1\n"));
    }
    send_cmd('s'); assert(strstr(uart,"STAT,b,56,"));
    puts("OK: 50 alternating synthetic events (no timing model)");
    send_cmd('l'); pulse(2,50);
    assert(strstr(uart,"TRIG,57,2\nPT1,57,") && strstr(uart,"END,"));
    send_cmd('b');
    poll_idle=0; idle_reads=stopped_reads=0;
    pulse(1,50);
    assert(strstr(uart,"SAVED,58,") && stopped_reads==8128 && !idle_reads);
    poll_idle=1;
    for(unsigned k=59;k<=1024;k++){
        pulse(1,3);
        assert(strstr(uart,"SAVED,") && erases==1);
    }
    feed(500,HIGH,HIGH);
    assert(erases==1);
    pulse(2,50);
    assert(strstr(uart,"SAVED,1025,") && erases==2);
    send_cmd('r'); assert(strstr(uart,"TRIG,1025,2\n") && strstr(uart,"END,"));
    send_cmd('<'); assert(strstr(uart,"TRIG,1024,1\n") && strstr(uart,"END,"));
    puts("OK: no idle budget, wrap to sector 1 and read previous sector");
    fail=1; pulse(2,50);
    assert(strstr(uart,"PT RAM ONLY\nTRIG,1026,2\nPT1,1026,") && strstr(uart,"END,"));
    puts("OK: live, RAM fallback");
}
