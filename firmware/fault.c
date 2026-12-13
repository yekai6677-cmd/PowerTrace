#include "board.h"
// The output stage is updated by the 100 us ISR, including both pulse edges.
static volatile uint8_t request;
static unsigned rnd=0xa2b99d71;
static unsigned active,remaining,gap,repeat;
void tick(void){
    ++ticks;
    unsigned cmd=request;
    request=0;
    if(cmd){ active=remaining=gap=repeat=0; }
    if(cmd==5){repeat=100;rnd^=ticks;}
    if(remaining){
        if(--remaining==0){
            if(active==4 && !(GPIOA->IDR&(1u<<3))) remaining=1;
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
    GPIOA->BSRR=bits|((224u^bits)<<16);
}
int main(void){
    for(int i=0;i<5;i++){
        GPIOA->PUPDR|=1u<<(i*2);
        mode(GPIOA,i,0);
    }
    for(int i=5;i<=7;i++){pin(i,0);mode(GPIOA,i,1);}
    SysTick_Config(1600);
    unsigned last=0,stable=0,when=0;
    for(;;){
        __WFI();
        unsigned k=~GPIOA->IDR&31;
        if(k!=last){when=ticks;last=k;}
        if(k!=stable&&ticks-when>=180){
            stable=k;
            for(unsigned j=0;j<5;j++)if(k&(1u<<j)){request=j+1;break;}
        }
    }
}
