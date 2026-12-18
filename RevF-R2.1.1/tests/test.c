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
    if (cmd=='q' || cmd=='s')
        for (unsigned i=0;i<220;++i) App_Run();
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
    for(unsigned i=0;i<80;++i) App_Run();
}
static void save_bytes(const char *name,const void *data,unsigned n){
    FILE *fp=fopen(name,"wb");
    assert(fp && fwrite(data,1,n,fp)==n);
    fclose(fp);
}
static void frame(const char *line){
    reset_line();
    while(*line){
        rx=(uint8_t)*line++;
        App_Run();
        assert(!rx);
    }
    for(unsigned i=0;i<200;++i) App_Run();
}
int main(int argc,char **argv){
    if (argc==2 && !strcmp(argv[1],"dc")){
        memset(nor,255,sizeof nor); App_Init();
        feed(110,941,932); send_cmd('v'); fputs(uart,stdout);
        feed(110,1431,1423); send_cmd('v'); fputs(uart,stdout);
        feed(110,1175,1157); send_cmd('v'); fputs(uart,stdout);
        return 0;
    }
    if (argc==3 && !strcmp(argv[1],"headroom")){
        memset(nor,255,sizeof nor); App_Init(); send_cmd('a');
        frame(argv[2]); fputs(uart,stdout);
        feed(199,1431,1423); send_cmd('q'); fputs(uart,stdout);
        feed(1,1431,1423); send_cmd('q'); fputs(uart,stdout);
        return 0;
    }
    if (argc==3 && !strcmp(argv[1],"link")){
        memset(nor,255,sizeof nor); App_Init(); send_cmd('a');
        send_cmd('q'); fputs(uart,stdout);
        char line[16];
        assert(strlen(argv[2])==11);
        snprintf(line,sizeof line,"%s\n",argv[2]);
        frame(line); fputs(uart,stdout);
        feed(220,HIGH,HIGH); send_cmd('q'); fputs(uart,stdout);
        reset_line(); feed(50,HIGH,1284); feed(800,HIGH,HIGH);
        assert(!len);
        feed(50,1284,1284); feed(750,HIGH,HIGH);
        for(unsigned i=0;i<80;++i) App_Run();
        fputs(uart,stdout);
        send_cmd('r');
        char *end=strchr(uart,'\n'); assert(end);
        end=strchr(end+1,'\n'); assert(end);
        end[1]=0; fputs(uart,stdout);
        return 0;
    }
    if (argc==2 && !strcmp(argv[1],"limits")){
        memset(nor,255,sizeof nor);
        App_Init(); send_cmd('a');
        frame("!BBDABBPIMI\n"); /* 0x1130, 0x11f8 and XOR 0xc8 */
        assert(!strcmp(uart,"SET,4400,4600\n"));
        feed(200,HIGH,HIGH);
        frame("!BBDABBPIMA\n"); /* bad checksum */
        assert(!strcmp(uart,"SETERR\n"));
        send_cmd('q');
        assert(strstr(uart,"R21,3,3,0,4400,4600,"));
        reset_line(); feed(50,1300,1300); feed(750,HIGH,HIGH);
        for(unsigned i=0;i<80;++i) App_Run();
        assert(strstr(uart,",5000,2\n")); /* same voltage, CH2 alone below threshold */
        send_cmd('r');
        assert(strstr(uart,"TRIG,1,2\nPT1,1,2,4600,10000,200,1000\n"));
        puts("R21: pair applied atomically, rejected bad checksum, saved CH2 raw threshold");
        return 0;
    }
    if(argc==2 && !strcmp(argv[1],"precheckio")){
        memset(nor,255,sizeof nor);
        App_Init(); send_cmd('b');
        faulty_address=4096+800; reads_to_fail=1;
        stopped_reads=idle_reads=0;
        pulse(1,50);
        assert(idle_reads==800 && stopped_reads==8156 && !erases);
        assert(strstr(uart,"SAVED,1,"));
        send_cmd('q');
        assert(strstr(uart,"R21,1,0,0,4500,4500,b,0,0,1,0,0,0,0,1,1,0,0,1\n"));
        puts("R211: precheck I/O failure discarded 800 B prefix, full slot rescan");
        return 0;
    }
    if(argc==2 && !strcmp(argv[1],"slotfail")){
        memset(nor,255,sizeof nor);
        App_Init();
        faulty_address=4096; reads_to_fail=2;
        pulse(1,50);
        assert(!erases && strstr(uart,"PT RAM ONLY\n") && !strstr(uart,"SAVED,"));
        assert(strstr(uart,"PT1,1,") && strstr(uart,"END,"));
        send_cmd('q');
        assert(strstr(uart,",1,0,0,0,2\n"));
        puts("R211: two failed reads, RAM frame only, no erase or false SAVED");
        return 0;
    }
    if(argc==2 && !strcmp(argv[1],"slotretry")){
        memset(nor,255,sizeof nor);
        App_Init();
        faulty_address=4096; reads_to_fail=1;
        pulse(1,50);
        assert(strstr(uart,"SAVED,1,") && !erases);
        send_cmd('q');
        assert(strstr(uart,",1,1,0,0,1\n"));
        send_cmd('r');
        assert(strstr(uart,"TRIG,1,1\n") && strstr(uart,"END,"));
        puts("R211: transient slot read retried, counted, saved and readable");
        return 0;
    }
    if(argc==2 && !strcmp(argv[1],"partial")){
        memset(nor,255,sizeof nor);
        App_Init(); send_cmd('b');
        stopped_reads=idle_reads=0;
        feed(100,HIGH,HIGH); /* 100 idle turns, 800 verified bytes */
        assert(idle_reads==800);
        poll_idle=0; pulse(1,50);
        assert(stopped_reads==7356 && !erases);
        assert(strstr(uart,"SAVED,1,3327,4990,5000,1\n"));
        send_cmd('q'); assert(strstr(uart,",b,0,0,1,0,"));
        /* A dirty byte immediately after the known blank prefix still forces erase. */
        nor[2*4096+800]=0;
        poll_idle=1; feed(100,HIGH,HIGH);
        poll_idle=0; pulse(1,50);
        assert(erases==1 && strstr(uart,"SAVED,2,"));
        puts("R21: 800 B blank prefix reused, dirty suffix erased only on event");
        return 0;
    }
    if (argc==2 && !strcmp(argv[1],"stall")){
        memset(nor,255,sizeof nor); App_Init();
        feed(199,HIGH,HIGH);
        busy_uart=1; send_cmd('q');
        feed(1,HIGH,HIGH);
        assert(!stops && !len);
        extra_ms+=50; App_Run();
        busy_uart=0;
        send_cmd('q');
        assert(strstr(uart,"R21,1,1,0,4500,4500,d,0,0,0,0,0,0,0,0,1,1,0,0\n"));
        frame("!BB");
        extra_ms+=310;
        for (unsigned i=0;i<30;++i) App_Run();
        assert(!strcmp(uart,"SETERR\n") && !stops);
        feed(4,LOW,HIGH); send_cmd('q');
        assert(strstr(uart,"R21,1,0,1,"));
        frame("!BBDABBPIMI\n");
        assert(!strcmp(uart,"BUSY\n"));
        feed(796,HIGH,HIGH);
        for(unsigned i=0;i<80;++i) App_Run();
        assert(strstr(uart,"SAVED,1,3327,4990,400,1\n"));
        puts("R21: TX timeout, incomplete configuration and query during capture");
        return 0;
    }
    if(argc==2){
        FILE *fp=fopen(!strcmp(argv[1],"r1")?"r1.bin":"nor.bin","rb");
        assert(fp && fread(nor,1,sizeof nor,fp)==sizeof nor);
        fclose(fp);
        const char *injections[]={"cutdata","cutmagic","payload","prepared","readback","erase"};
        for(unsigned i=0;i<sizeof injections/sizeof *injections;++i)
            if(!strcmp(argv[1],injections[i])) fault=(enum Fault)(i+1);
        if(fault){
            if(fault==ERASE) memset(nor+12288,0,4096);
            App_Init(); send_cmd('2');
            pulse(2,50);
            assert(!strstr(uart,"SAVED,"));
            save_bytes("cut.bin",nor,sizeof nor);
            return 0;
        }
        if(!strcmp(argv[1],"committed")){
            fp=fopen("cut.bin","rb"); assert(fp && fread(nor,1,sizeof nor,fp)==sizeof nor);
            fclose(fp);
            App_Init(); send_cmd('r');
            assert(strstr(uart,"TRIG,3,2\nPT1,3,") && strstr(uart,"END,"));
            send_cmd('<'); assert(strstr(uart,"TRIG,2,1\nPT1,2,"));
            return 0;
        }
        if(!strcmp(argv[1],"repair")){
            fp=fopen("cut.bin","rb"); assert(fp && fread(nor,1,sizeof nor,fp)==sizeof nor);
            fclose(fp);
            App_Init(); send_cmd('r');
            assert(strstr(uart,"TRIG,2,1\nPT1,2,") && !strstr(uart,"TRIG,3,1"));
            send_cmd('2'); pulse(2,50); send_cmd('r');
            assert(strstr(uart,"TRIG,3,2\nPT1,3,") && erases==1);
            return 0;
        }
        if (!strcmp(argv[1],"transient") || !strcmp(argv[1],"persistent")){
            faulty_address=8192; /* newest record, ID 2 */
            reads_to_fail=!strcmp(argv[1],"transient")?1:2;
            App_Init();
            if (!strcmp(argv[1],"transient")){
                send_cmd('r'); assert(strstr(uart,"TRIG,2,1\nPT1,2,"));
                puts("R21: transient startup read retried, latest ID retained");
            } else {
                assert(strstr(uart,"PT RAM ONLY"));
                pulse(1,50);
                assert(!erases && strstr(uart,"PT1,") && !strstr(uart,"SAVED,"));
                save_bytes("protected.bin",nor,sizeof nor);
                puts("R21: persistent startup read failure protects historical records");
            }
            return 0;
        }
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
    send_cmd('a');
    feed(200,HIGH,LOW);
    unsigned initial_stops=stops;
    send_cmd('q');
    assert(!strncmp(uart,"R21,3,1,0,4500,4500,d,",strlen("R21,3,1,0,4500,4500,d,")));
    assert(stops==initial_stops);
    feed(10,HIGH,HIGH);
    send_cmd('q');
    assert(strstr(uart,"R21,3,3,0,"));
    send_cmd('s');
    assert(!strncmp(uart,"STAT,d,",7) && stops==initial_stops);
    puts("R21: query preserves armed channels and DMA");
    send_cmd('1');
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
    assert(stopped_reads==8156 && !idle_reads);
    assert(strstr(uart,"SAVED,1,4990,3327,5000,2\n"));
    assert(led_edges==2);
    puts("OK: default CH1 and opt-in CH2 event");
    send_cmd('1');
    send_cmd('r');
    assert(!strncmp(uart,"TRIG,1,2\nPT1,1,2,4500,10000,200,1000\n",37));
    assert(strstr(uart,"END,"));
    send_cmd('b');
    stopped_reads=idle_reads=0;
    async_tx=0;
    pulse(1,50);
    assert(async_tx==strlen("SAVED,2,3327,4990,5000,1\n"));
    puts("R21: entire burst summary sent after restart");
    printf("b: stopped NOR reads %u B, background %u B\n",stopped_reads,idle_reads);
    assert(strstr(uart,"SAVED,2,3327,4990,5000,1\n"));
    assert(idle_reads==4096 && stopped_reads==4060 && !erases);
    send_cmd('q');
    assert(strstr(uart,"R21,1,0,0,4500,4500,b,0,1,0,0,0,0,0,2,1,0,0,0\n"));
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
    for(unsigned i=0;i<80;++i) App_Run();
    assert(strstr(uart,"SAVED,5,4990,3327,5000,2\n"));
    puts("OK: CH2 only, glitches, tie, clipping, overlapping CH1 glitch");

    /* Dirty end of an otherwise empty slot. Never pre-erase. */
    nor[6*4096+4095]=0;
    feed(500,HIGH,HIGH); assert(!erases);
    pulse(2,50); assert(erases==1 && strstr(uart,"SAVED,6,"));
    send_cmd('s'); assert(strstr(uart,"STAT,b,6,47,47,0,1,3,0\n"));
    send_cmd('q');
    assert(strstr(uart,",b,0,4,1,1,47,47,0,6,1,0,47,0\n"));
    puts("R21: precheck hit/miss and injected 47 ms erase accounting");
    HAL_ADC_ErrorCallback(&hadc1);
    reset_line(); App_Run(); assert(strstr(uart,"OVERRUN") && active);
    send_cmd('s'); assert(strstr(uart,"STAT,b,6,47,47,1,1,3,0\n"));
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
    assert(strstr(uart,"SAVED,58,") && stopped_reads==8156 && !idle_reads);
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
