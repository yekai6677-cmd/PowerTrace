#include "board.h"
volatile uint32_t ticks;
extern uint32_t _initial,_data,_edata,_bss,_end;
static void trap(void){for(;;)__WFI();}
void reset(void){
    uint32_t *src=&_initial;
    for(uint32_t *p=&_data;p<&_edata;) *p++=*src++;
    for(uint32_t *p=&_bss;p<&_end;) *p++=0;
    SCB->VTOR=0x08000000;
    RCC->IOPENR|=RCC_IOPENR_GPIOAEN|RCC_IOPENR_GPIOBEN;
    (void)RCC->IOPENR;
    main();
    trap();
}
typedef void(*handler)(void);
__attribute__((section(".vectors"),used))
const handler vector[48]={[0]=(handler)0x20002000,[1]=reset,[2 ... 14]=trap,[15]=tick,[16 ... 47]=trap};
