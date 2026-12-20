/* FaultBox Rev C. TIM3 owns both pulse edges. SysTick remains HAL's 1 ms clock. */
#include "app.h"
#include "main.h"
#include "pulse.h"

extern TIM_HandleTypeDef htim3;
static volatile uint8_t request;
static const uint16_t keys[] = {KEY1_Pin, KEY2_Pin, KEY3_Pin, KEY4_Pin, KEY5_Pin};

void App_Init(void)
{
    HAL_GPIO_WritePin(GPIOA, LOAD_A_Pin | LOAD_B_Pin | EVENT_LED_Pin, GPIO_PIN_RESET);
    __HAL_TIM_CLEAR_FLAG(&htim3, TIM_FLAG_UPDATE);
    if (HAL_TIM_Base_Start_IT(&htim3) != HAL_OK) Error_Handler();
}

void HAL_TIM_PeriodElapsedCallback(TIM_HandleTypeDef *timer)
{
    static uint32_t ticks;
    static unsigned previous;
    if (timer != &htim3) return;
    unsigned command = request;
    request = 0;
    unsigned held = HAL_GPIO_ReadPin(GPIOA, KEY4_Pin) == GPIO_PIN_RESET;
    unsigned bits = pulse(command, held, ++ticks);
    if (bits != previous) {
        /* Open the old load before enabling a different one. */
        uint16_t off = (uint16_t)(previous & ~bits);
        if (off) HAL_GPIO_WritePin(GPIOA, off, GPIO_PIN_RESET);
        if (bits) HAL_GPIO_WritePin(GPIOA, (uint16_t)bits, GPIO_PIN_SET);
        previous = bits;
    }
}

void App_Run(void)
{
    static uint32_t last_ms, changed_ms;
    static uint8_t last, stable;
    uint32_t now = HAL_GetTick();
    if (now == last_ms) {
        __WFI();
        return;
    }
    last_ms = now;
    uint8_t key = 0;
    /* Priority goes to RESET when several keys are pressed. */
    for (unsigned i = 0; i < 5; ++i) {
        if (HAL_GPIO_ReadPin(GPIOA, keys[i]) == GPIO_PIN_RESET) {
            key = (uint8_t)(i + 1);
            break;
        }
    }
    if (key != last) {
        last = key;
        changed_ms = now;
    }
    if (key != stable && now - changed_ms >= 18u) {
        stable = key;
        if (key) request = key;
    }
}
