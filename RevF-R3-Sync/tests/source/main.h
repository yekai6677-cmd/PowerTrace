/* Only the U7 pin/timer boundary is simulated. */
#include <stdint.h>
#include <assert.h>
#include <stdio.h>
typedef int TIM_HandleTypeDef;
typedef struct { unsigned Pin, Mode, Pull, Speed, Alternate; } GPIO_InitTypeDef;
enum { GPIOA, GPIOB, GPIO_PIN_7=128, GPIO_PIN_8=256,
       KEY1_Pin=1, KEY2_Pin=2, KEY3_Pin=4, KEY4_Pin=8, KEY5_Pin=16,
       LOAD_A_Pin=64, LOAD_B_Pin=128, EVENT_LED_Pin=32,
       GPIO_MODE_ANALOG, GPIO_MODE_OUTPUT_OD, GPIO_NOPULL, GPIO_SPEED_FREQ_LOW };
enum { GPIO_PIN_RESET, GPIO_PIN_SET, HAL_OK=0 };
static unsigned keys_down, pa, pb, analog, od, ticks100;
#define __HAL_RCC_GPIOB_CLK_ENABLE() ((void)0)
#define __HAL_TIM_CLEAR_FLAG(t,f) ((void)0)
#define HAL_TIM_Base_Start_IT(t) 0
#define Error_Handler() assert(0)
#define __WFI() ((void)0)
#define HAL_GetTick() (ticks100/10)
#define HAL_GPIO_ReadPin(port,pin) (!(keys_down & (pin)))
static inline void HAL_GPIO_Init(unsigned port, GPIO_InitTypeDef *p){
    assert(port==GPIOB && p->Pull==GPIO_NOPULL);
    if(p->Mode==GPIO_MODE_ANALOG) analog |= p->Pin;
    else {
        assert(p->Mode==GPIO_MODE_OUTPUT_OD && p->Pin==GPIO_PIN_7);
        assert((analog & GPIO_PIN_8) && (pb & GPIO_PIN_7));
        od |= p->Pin;
    }
}
static void HAL_GPIO_WritePin(unsigned port,unsigned bits,unsigned high){
    unsigned *bank=port==GPIOA ? &pa : &pb;
    if(high) *bank |= bits; else *bank &= ~bits;
    assert((pa & 192)!=192);
}
