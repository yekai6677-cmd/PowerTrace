#include "main.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
void App_Init(void);
void App_Run(void);
int hspi1, huart1;
static unsigned char flash[4096], op, id=0x40, sr;
static int off, fail=-1, writes, selected;
static char response[100], ch;
#define CHECK(x) do {if(!(x)){printf("FAIL line %d: %s [%s]\n",__LINE__,#x,response);exit(1);}}while(0)
void HAL_GPIO_WritePin(int port,int pin,int high){
    CHECK(port==1 && pin==16);
    selected=high==GPIO_PIN_RESET;
    op=0;
}
int HAL_SPI_Transmit(int *bus,uint8_t *b,int n,int timeout){
    CHECK(bus==&hspi1 && selected && timeout>0);
    if(op==2){
        CHECK(sr==2 && n==32 && off==writes*32 && off<3200);
        for(int i=0;i<n;i++) flash[off+i]&=b[i];
        writes++; sr=0;
        return HAL_OK;
    }
    CHECK(!op);
    op=b[0];
    if(op==3 || op==2){
        CHECK(n==4 && b[1]==63 && b[2]>=240);
        off=(b[2]-240)*256+b[3];
    }else if(op==6){CHECK(n==1 && !sr);sr=2;}
    else CHECK(n==1 && (op==0x9f || op==5));
    return HAL_OK;
}
int HAL_SPI_Receive(int *bus,uint8_t *b,int n,int timeout){
    CHECK(bus==&hspi1 && selected && timeout>0);
    if(op==0x9f){ CHECK(n==3); b[0]=0xef;b[1]=id;b[2]=0x16; }
    else if(op==5){ CHECK(n==1); *b=sr; }
    else{
        CHECK(op==3 && off+n<=4096);
        if(fail>=off && fail<off+n) return HAL_ERROR;
        memcpy(b,flash+off,n);
    }
    return HAL_OK;
}
uint32_t HAL_GetTick(void){static unsigned ticks; return ticks++;}
int HAL_UART_Receive(int *bus,uint8_t *b,int n,int timeout){
    CHECK(bus==&huart1 && n==1 && timeout>0); *b=ch;return HAL_OK;
}
int HAL_UART_Transmit(int *bus,uint8_t *b,int n,int timeout){
    CHECK(bus==&huart1 && timeout>0 && n>0 && n<100 && !response[0]);
    memcpy(response,b,n);response[n]=0;return HAL_OK;
}
static void expect(const char *input,const char *out){
    response[0]=0;
    while(*input){ch=*input++;App_Run();}
    CHECK(!strcmp(response,out) && !selected);
}
int main(void){
    memset(flash,255,sizeof flash);
    App_Init();
    expect("?","EF4016,BLANK\n");
    id=0x70;expect("WRITE100\n","EF7016,ID\n");id=0x40;
    flash[4095]=0;expect("WRITE100\n","EF4016,USED\n");flash[4095]=255;
    fail=4095;expect("WRITE100\n","EF4016,IO\n");fail=-1;
    CHECK(!writes);
    puts("PASS guard");
    expect("WRITE10X\n","");
    expect("WRITE100\n","EF4016,WRITE,100,E4E64859\n");
    CHECK(writes==100);
    expect("WRITE100\n","EF4016,USED\n");
    CHECK(writes==100);
    puts("PASS write");
    App_Init();
    expect("V","EF4016,VERIFY,100,E4E64859\n");
    flash[0]^=1;
    expect("V","EF4016,MISMATCH,1\n");
    flash[0]^=1;
    memset(flash+3168,255,32);
    App_Init();
    expect("V","EF4016,MISMATCH,100\n");
    expect("WRITE100\n","EF4016,USED\n");
    CHECK(writes==100 && !sr);
    puts("PASS restart");
}
