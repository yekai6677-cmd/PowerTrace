// W25Q32. 1 sector per capture. Store 16-bit mV, then commit the header last.
static unsigned latest,cursor;
static int storage;
static uint8_t spi(uint8_t out){
    uint8_t in=0;
    for(unsigned m=128;m;m>>=1){
        pin(7,out&m); pin(5,1);
        in=(in<<1)|((GPIOA->IDR>>6)&1); pin(5,0);
    }
    return in;
}
static void cs(void){pin(4,0);}
static void end(void){pin(4,1);}
static void address(unsigned op,unsigned addr){
    cs();spi(op);spi(addr>>16);spi(addr>>8);spi(addr);
}
static uint32_t get32(void){
    uint32_t v=0;
    for(int i=0;i<4;i++)v|=(uint32_t)spi(255)<<(8*i);
    return v;
}
static uint32_t sector(unsigned seq){return (seq&1023)<<12;}
#define MAGIC (0x50543100u+CHANNELS)
static unsigned read_id(unsigned a){
    address(3,a);
    unsigned magic=get32(),id=get32(),inv=get32();
    end();
    return magic==MAGIC && id==~inv?id:0;
}
static void init_log(void){
    pin(4,1);mode(GPIOA,4,1);mode(GPIOA,5,1);mode(GPIOA,6,0);mode(GPIOA,7,1);
    cs();spi(0x9f);
    unsigned vendor=spi(255),family=spi(255),size=spi(255);
    end();
    storage=vendor==0xef && family==0x40 && size==0x16;
    if(storage)for(int i=0;i<1024;i++){
        unsigned id=read_id(sector(i));
        if(id>latest&&sector(id)==sector(i))latest=id;
    }
}
static void write_start(unsigned cmd,unsigned a){
    cs();spi(6);end();address(cmd,a);
}
static int finish(void){
    end();
    uint32_t start=ticks;
    for(;;){
        cs();spi(5);unsigned busy=spi(255)&1;end();
        if(!busy)return 1;
        if(ticks-start>800)return 0;
    }
}
static int save(unsigned limit){
    const unsigned a=sector(latest);
    write_start(0x20,a);
    if(!finish())return 0;
    unsigned sum=0;
    for(unsigned i=0;i<1000*CHANNELS;i++){
        unsigned off=32+i*2;
        if(!i||!(off&255))write_start(2,a+off);
        unsigned x=sample(i);
        spi(x);spi(x>>8);sum+=x;
        if(((off&255)==254||i+1==1000*CHANNELS)&&!finish())return 0;
    }
    unsigned fields[]={MAGIC,latest,~latest,limit,sum};
    write_start(2,a);
    for(unsigned j=0;j<sizeof(fields);j++)spi(((const uint8_t*)fields)[j]);
    return finish()&&read_id(a)==latest;
}
static void transmit(int history,unsigned limit){
    unsigned id=history?cursor:latest,a=sector(id),expected=0,sum=0;
    if(history){
        if(!storage||!id||read_id(a)!=id){puts_serial("EMPTY\n");return;}
        address(3,a+12);limit=get32();expected=get32();end();
        address(3,a+32);
    }
    puts_serial("PT1,");number(id);tx(',');number(CHANNELS);tx(',');number(limit);
    puts_serial(",10000,200,1000\n");
    for(unsigned i=0;i<1000*CHANNELS;i++){
        unsigned x;
        if(history){x=spi(255);x|=(unsigned)spi(255)<<8;}
        else x=sample(i);
        sum+=x;number(x);tx(i%CHANNELS==CHANNELS-1?'\n':',');
    }
    if(history)end();
    puts_serial(history&&sum!=expected?"CORRUPT,":"END,");number(sum);tx('\n');
}
