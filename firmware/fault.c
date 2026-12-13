#include "board.h"
// The output stage is updated by the 100 us ISR, including both pulse edges.
static volatile uint8_t request;
#include "pulse.h"
void tick(void){
    ++ticks;
    unsigned cmd=request;
    request=0;
    unsigned bits=pulse(cmd,!(GPIOA->IDR&(1u<<3)),ticks);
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
