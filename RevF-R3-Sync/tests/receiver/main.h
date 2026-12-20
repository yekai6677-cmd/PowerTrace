/* U4 GPIO, EXTI and clock at the hardware boundary, plus the R2 HAL shim. */
#include "../../../RevF-R2/tests/main.h"
#define PT_TX_READY() 1
#define PT_TX_BYTE(p) ((void)emit((p),1))
static unsigned time100, stopped, inject_on_stop;
#undef HAL_GetTick
#define HAL_GetTick() (time100/10u)
enum {GPIOB=10, GPIO_PIN_12=4096, GPIO_NOPULL, GPIO_MODE_IT_FALLING, EXTI4_15_IRQn};
typedef struct { unsigned Pin, Mode, Pull; } GPIO_InitTypeDef;
static unsigned level=1, exti_on, irq_mask;
#define __HAL_RCC_GPIOB_CLK_ENABLE() ((void)0)
#define __HAL_GPIO_EXTI_CLEAR_FALLING_IT(x) ((void)0)
#define HAL_NVIC_SetPriority(a,b,c) ((void)0)
#define HAL_NVIC_EnableIRQ(x) (exti_on=1)
#define HAL_GPIO_ReadPin(a,b) level
#define __get_PRIMASK() irq_mask
#define __disable_irq() (irq_mask=1)
#define __set_PRIMASK(x) (irq_mask=(x))
static inline void HAL_GPIO_Init(unsigned port, GPIO_InitTypeDef *pin){
    assert(port==GPIOB && pin->Pin==GPIO_PIN_12);
    assert(pin->Mode==GPIO_MODE_IT_FALLING && pin->Pull==GPIO_NOPULL);
}
void EXTI4_15_IRQHandler(void);
void HAL_GPIO_EXTI_Falling_Callback(uint16_t pin);
#define HAL_GPIO_EXTI_IRQHandler(pin) HAL_GPIO_EXTI_Falling_Callback(pin)
static void set_level(unsigned high){
    unsigned fell=level && !high;
    level=high;
    if(fell && exti_on){
        assert(!irq_mask);
        EXTI4_15_IRQHandler();
    }
}
static int stop_timer(void){
    ++stopped;
    active=0;
    if(inject_on_stop){
        inject_on_stop=0;
        set_level(0);
        set_level(1);
    }
    return 0;
}
#undef HAL_TIM_Base_Stop
#define HAL_TIM_Base_Stop(t) stop_timer()
