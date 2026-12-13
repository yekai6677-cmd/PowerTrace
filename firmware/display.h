// SSD1306 at 0x3c. A page at a time, no frame buffer.
#define SCL 64u
#define SDA 128u
static void bus(unsigned bits){
    GPIOB->BSRR=bits|((192u^bits)<<16);
    for(volatile unsigned i=0;i<7;i++)__NOP();
}
static void send8(unsigned x){
    for(unsigned k=128;k;k>>=1){
        unsigned bit=(x&k)?SDA:0;
        bus(bit);bus(bit|SCL);bus(bit);
    }
    bus(SDA);bus(SCL|SDA);bus(SDA);
}
static void begin(unsigned type){
    bus(192);bus(SCL);bus(0);send8(0x78);send8(type);
}
static void stop(void){bus(0);bus(SCL);bus(192);}
static void oled_init(void){
    GPIOB->OTYPER|=192;
    bus(192);mode(GPIOB,6,1);mode(GPIOB,7,1);
    const uint8_t cmd[]={0xae,0xd5,0x80,0xa8,63,0xd3,0,0x40,0x8d,0x14,0x20,2,0xa1,0xc8,0xda,0x12,0x81,0x86,0xd9,0xf1,0xdb,0x40,0xa4,0xa6,0xaf};
    begin(0);for(unsigned i=0;i<sizeof cmd;i++)send8(cmd[i]);stop();
    for(unsigned j=0;j<8;j++){
        begin(0);send8(0xb0+j);send8(0);send8(16);stop();
        begin(64);for(unsigned i=0;i<128;i++)send8(0);stop();
    }
}
static void glyph(char c){
    static const char chars[]="0123456789ACDEHILMNOPRSTV+ ";
    static const uint8_t font[][5]={
        {62,65,65,65,62},{0,66,127,64,0},{98,81,73,73,70},{34,65,73,73,54},
        {24,20,18,127,16},{39,69,69,69,57},{62,73,73,73,50},{1,113,9,5,3},
        {54,73,73,73,54},{38,73,73,73,62},{126,9,9,9,126},{62,65,65,65,34},
        {127,65,65,34,28},{127,73,73,73,65},{127,8,8,8,127},{0,65,127,65,0},
        {127,64,64,64,64},{127,2,12,2,127},{127,4,8,16,127},{62,65,65,65,62},
        {127,9,9,9,6},{127,9,25,41,70},{38,73,73,73,50},{1,1,127,1,1},
        {31,32,64,32,31},{8,8,62,8,8},{0,0,0,0,0}};
    unsigned n=0;
    while(chars[n]&&chars[n]!=c)++n;
    if(!chars[n])--n;
    for(unsigned i=0;i<5;i++)send8(font[n][i]);
    send8(0);
}
static void row(unsigned page,const char *label,unsigned value,const char *unit){
    begin(0);send8(0xb0+page);send8(0);send8(16);stop();
    begin(64);
    for(;*label;label++)glyph(*label);
    unsigned scale=100000;
    while(scale){
        glyph('0'+value/scale%10);
        scale/=10;
    }
    while(*unit)glyph(*unit++);
    for(int i=0;i<5;i++)glyph(' ');
    stop();
}
