/* Rev F candidate, based on the Rev C HAL recorder. STM32G030C8, HSI16, TIM3 -> ADC1 -> DMA1. */
#include "main.h"
#include "app.h"
#include "detector.h"
#include <string.h>

extern ADC_HandleTypeDef hadc1;
extern I2C_HandleTypeDef hi2c1;
extern SPI_HandleTypeDef hspi1;
extern UART_HandleTypeDef huart1;
extern TIM_HandleTypeDef htim3;

#define POINTS 1000u
#define CHANNELS 2u
#define FRAMES 1024u
#define PRE 200u
#define VREF_MV 3300u
/* A 4096-byte ring leaves headroom for HAL, the stack, and small I/O buffers.
 * The event and history streams are emitted only when DMA is stopped. */
static volatile uint16_t ring[FRAMES * CHANNELS] __attribute__((aligned(4)));
static uint32_t pos, offset, limit_mv = 4500;
static Detector state;
static uint8_t out[96];
static unsigned used;
static volatile uint8_t dma_error;
static uint8_t mode = 'd';  /* deferred by default, b = burst, l = live PT1 */
static uint32_t pause_ms, max_pause_ms, overruns;

static void flush(void)
{
    if (used) {
        if (HAL_UART_Transmit(&huart1, out, (uint16_t)used, 40) != HAL_OK) {
            HAL_GPIO_WritePin(EVENT_LED_GPIO_Port, EVENT_LED_Pin, GPIO_PIN_SET);
        }
        used = 0;
    }
}

static void put_byte(char c)
{
    out[used++] = (uint8_t)c;
    if (used == sizeof out) flush();
}

static void text(const char *s)
{
    while (*s) put_byte(*s++);
}

static void number(uint32_t n)
{
    char digits[10];
    unsigned i = 0;
    do {
        digits[i++] = (char)('0' + n % 10u);
        n /= 10u;
    } while (n);
    while (i) put_byte(digits[--i]);
}

static unsigned mv(unsigned raw)
{
    return (raw * VREF_MV * 43u + 20475u) / 40950u;
}

static unsigned sample(unsigned index)
{
    return mv(ring[(offset * CHANNELS + index) % (FRAMES * CHANNELS)]);
}

#include "screen.h"
#include "journal.h"

void HAL_ADC_ErrorCallback(ADC_HandleTypeDef *adc)
{
    if (adc == &hadc1) dma_error = 1;
}

static void start_capture(void)
{
    state = (Detector){0};
    dma_error = 0;
    pos = 0;
    __HAL_ADC_CLEAR_FLAG(&hadc1, ADC_FLAG_OVR);
    __HAL_TIM_SET_COUNTER(&htim3, 0);
    if (HAL_ADC_Start_DMA(&hadc1, (uint32_t *)(void *)ring, FRAMES * CHANNELS) != HAL_OK ||
        HAL_TIM_Base_Start(&htim3) != HAL_OK) Error_Handler();
}

static void stop_capture(void)
{
    if (HAL_TIM_Base_Stop(&htim3) != HAL_OK ||
        HAL_ADC_Stop_DMA(&hadc1) != HAL_OK) Error_Handler();
}

static void event(void)
{
    HAL_GPIO_WritePin(EVENT_LED_GPIO_Port, EVENT_LED_Pin, GPIO_PIN_SET);
    if (++latest == 0) latest = 1;
    cursor = latest;
    unsigned low = 0, minima[2] = {65535u, 65535u};
    for (unsigned i = PRE; i < POINTS; ++i) {
        for (unsigned ch = 0; ch < CHANNELS; ++ch) {
            unsigned v = sample(i * CHANNELS + ch);
            if (v < minima[ch]) minima[ch] = v;
            if (!ch && low == i - PRE && v < limit_mv) ++low;
        }
    }
    if (storage && !journal_write(limit_mv)) {
        storage = 0;
        text("PT RAM ONLY\n");
    }
    if (mode != 'b' || !storage) {
        row(0, storage ? "ID    " : "RAM   ", latest, "");
        row(2, "MIN1  ", minima[0], " MV");
        row(4, "TIME  ", low * 100u, low == 800 ? " US+" : " US");
        row(6, "MIN2  ", minima[1], " MV");
    }
    if (!storage || mode == 'l') {
        /* With no durable copy this is our only opportunity to export. */
        transmit(0, limit_mv);
    } else {
        text("SAVED,"); number(latest); put_byte(','); number(minima[0]);
        put_byte(','); number(minima[1]); put_byte(','); number(low * 100u);
        if (low == POINTS - PRE) put_byte('+');
        put_byte('\n'); flush();
    }
    HAL_GPIO_WritePin(EVENT_LED_GPIO_Port, EVENT_LED_Pin, GPIO_PIN_RESET);
}

void App_Init(void)
{
    HAL_Delay(100);
    journal_open();
    oled_init();
    if (HAL_ADCEx_Calibration_Start(&hadc1) != HAL_OK) Error_Handler();
    row(0, storage ? "ID    " : "RAM   ", latest, "");
    row(2, "LIMIT ", limit_mv, " MV");
    text(storage ? "PT READY\n" : "PT RAM ONLY\n");
    flush();
    start_capture();
}

static void command(uint8_t cmd)
{
    if (cmd != 'r' && cmd != '<' && cmd != '+' && cmd != '-' && cmd != '?' &&
        cmd != 'l' && cmd != 'b' && cmd != 'd' && cmd != 's') return;
    stop_capture();
    if (cmd == 'b' || cmd == 'l' || cmd == 'd') {
        mode = cmd;
        text("MODE,"); put_byte((char)mode); put_byte('\n');
    } else if (cmd == 's') {
        text("STAT,"); put_byte((char)mode); put_byte(','); number(latest);
        put_byte(','); number(pause_ms); put_byte(','); number(max_pause_ms);
        put_byte(','); number(overruns); put_byte(','); number(storage != 0);
        put_byte('\n');
    } else if (cmd == 'r' || cmd == '<') {
        if (cmd == 'r') cursor = latest;
        else if (cursor) --cursor;
        transmit(1, limit_mv);
    } else {
        if (cmd == '+' && limit_mv < 11900u) limit_mv += 100u;
        if (cmd == '-' && limit_mv > 100u) limit_mv -= 100u;
        row(2, "LIMIT ", limit_mv, " MV");
        text("LIMIT,"); number(limit_mv); put_byte('\n');
    }
    flush();
    start_capture();
}

void App_Run(void)
{
    /* Process only completed pairs. Leave 24 frames between 1000 retained
       samples and wrap-around. Discard a capture if this margin is exceeded. */
    uint32_t left = __HAL_DMA_GET_COUNTER(hadc1.DMA_Handle);
    uint32_t head = ((FRAMES * CHANNELS - left) / CHANNELS) & (FRAMES - 1u);
    if (dma_error || __HAL_ADC_GET_FLAG(&hadc1, ADC_FLAG_OVR) ||
        ((head - pos) & (FRAMES - 1u)) > FRAMES - POINTS) {
        stop_capture();
        ++overruns;
        text("OVERRUN\n"); flush();
        start_capture();
        return;
    }
    if (pos != head) {
        int action = advance(&state, mv(ring[pos * CHANNELS]), limit_mv);
        if (action == 1) offset = (pos + FRAMES - PRE) & (FRAMES - 1u);
        pos = (pos + 1u) & (FRAMES - 1u);
        if (action == 2) {
            uint32_t before = HAL_GetTick();
            stop_capture();
            event();
            start_capture();
            pause_ms = HAL_GetTick() - before;
            if (pause_ms > max_pause_ms) max_pause_ms = pause_ms;
        }
        return;
    }
    if (__HAL_UART_GET_FLAG(&huart1, UART_FLAG_ORE)) __HAL_UART_CLEAR_OREFLAG(&huart1);
    if (!state.post && __HAL_UART_GET_FLAG(&huart1, UART_FLAG_RXNE)) {
        uint8_t c;
        if (HAL_UART_Receive(&huart1, &c, 1, 0) == HAL_OK) command(c);
    }
}
