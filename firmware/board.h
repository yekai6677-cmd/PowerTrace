#pragma once
#include "stm32g030xx.h"
static inline void mode(GPIO_TypeDef *p, unsigned bit, unsigned m){
    p->MODER=(p->MODER&~(3u<<(2*bit)))|(m<<(2*bit));
}
static inline void pin(unsigned bit,unsigned on){
    GPIOA->BSRR=1u<<(bit+(on?0:16));
}
extern volatile uint32_t ticks;
void tick(void);
int main(void);
