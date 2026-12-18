/* Rev F R2, based on Rev F R1. STM32G030C8, HSI16, TIM3 -> ADC1 -> DMA1. */
#include "main.h"
#include "app.h"
#include "detector.h"
#include <string.h>

extern ADC_HandleTypeDef hadc1;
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
static Detector state[CHANNELS];
static unsigned trigger_mask = 1, trigger_ch; /* bitmask and zero-based winning index */
static uint8_t out[96];
static unsigned used;
static volatile uint8_t dma_error;
static uint8_t mode = 'd';  /* deferred by default, b = burst, l = live PT1 */
static uint32_t pause_ms, max_pause_ms, overruns, tx_errors;

static void flush(void)
{
    if (used) {
        if (HAL_UART_Transmit(&huart1, out, (uint16_t)used, 40) != HAL_OK) {
            ++tx_errors;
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

/* DMA is stopped for the whole event. Convert the retained window in
 * place exactly once, then reuse it for Flash write, verify and PT1. */
static unsigned sample(unsigned index)
{
    return ring[(offset * CHANNELS + index) % (FRAMES * CHANNELS)];
}

#include "journal.h"

void HAL_ADC_ErrorCallback(ADC_HandleTypeDef *adc)
{
    if (adc == &hadc1) dma_error = 1;
}

static void start_capture(void)
{
    memset(state, 0, sizeof state);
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
    if (++latest == 0) latest = 1;
    cursor = latest;
    unsigned low = 0, minima[2] = {65535u, 65535u};
    for (unsigned i = 0; i < POINTS; ++i) {
        unsigned base = ((offset + i) % FRAMES) * CHANNELS;
        for (unsigned ch = 0; ch < CHANNELS; ++ch) {
            unsigned v = mv(ring[base + ch]);
            ring[base + ch] = (uint16_t)v;
            if (i < PRE) continue;
            if (v < minima[ch]) minima[ch] = v;
            if (ch == trigger_ch && low == i - PRE && v < limit_mv) ++low;
        }
    }
    if (storage && !journal_write(limit_mv)) {
        storage = 0;
        text("PT RAM ONLY\n");
    }
    if (!storage || mode == 'l') {
        /* With no durable copy this is our only opportunity to export. */
        transmit(0, limit_mv);
    } else {
        text("SAVED,"); number(latest); put_byte(','); number(minima[0]);
        put_byte(','); number(minima[1]); put_byte(','); number(low * 100u);
        if (low == POINTS - PRE) put_byte('+');
        put_byte(','); number(trigger_ch + 1u);
        put_byte('\n'); flush();
    }
}

void App_Init(void)
{
    HAL_Delay(100);
    journal_open();
    if (HAL_ADCEx_Calibration_Start(&hadc1) != HAL_OK) Error_Handler();
    text(storage ? "PT READY\n" : "PT RAM ONLY\n");
    flush();
    start_capture();
}

/* Read completed pairs only. A DC level at power-on never needs a trigger. */
static void dc_snapshot(void)
{
    enum { WINDOW = 100 };
    unsigned valid = state[0].valid > state[1].valid ? state[0].valid : state[1].valid;
    if (valid < WINDOW) {
        text("DCWAIT,"); number(valid); put_byte('\n');
        return;
    }
    text("DC,"); number(WINDOW);
    for (unsigned ch = 0; ch < CHANNELS; ++ch) {
        unsigned sum = 0, low = 65535u, high = 0;
        for (unsigned i = 1; i <= WINDOW; ++i) {
            unsigned frame = (pos + FRAMES - i) & (FRAMES - 1u);
            unsigned v = mv(ring[frame * CHANNELS + ch]);
            sum += v;
            if (v < low) low = v;
            if (v > high) high = v;
        }
        put_byte(','); number((sum + WINDOW / 2) / WINDOW);
        put_byte(','); number(high - low);
    }
    put_byte('\n');
}

static void command(uint8_t cmd)
{
    if (cmd != 'r' && cmd != '<' && cmd != '+' && cmd != '-' && cmd != '?' &&
        cmd != '1' && cmd != '2' && cmd != 'a' && cmd != 'v' &&
        cmd != 'l' && cmd != 'b' && cmd != 'd' && cmd != 's') return;
    stop_capture();
    if (cmd == 'v') {
        dc_snapshot();
    } else if (cmd == '1' || cmd == '2' || cmd == 'a') {
        trigger_mask = cmd == 'a' ? 3u : (unsigned)(cmd - '0');
        text("ARM,"); number(trigger_mask); put_byte('\n');
    } else if (cmd == 'b' || cmd == 'l' || cmd == 'd') {
        mode = cmd;
        text("MODE,"); put_byte((char)mode); put_byte('\n');
    } else if (cmd == 's') {
        text("STAT,"); put_byte((char)mode); put_byte(','); number(latest);
        put_byte(','); number(pause_ms); put_byte(','); number(max_pause_ms);
        put_byte(','); number(overruns); put_byte(','); number(storage != 0);
        put_byte(','); number(trigger_mask);
        put_byte(','); number(tx_errors);
        put_byte('\n');
    } else if (cmd == 'r' || cmd == '<') {
        if (cmd == 'r') cursor = latest;
        else if (cursor) --cursor;
        transmit(1, limit_mv);
    } else {
        if (cmd == '+' && limit_mv < 11900u) limit_mv += 100u;
        if (cmd == '-' && limit_mv > 100u) limit_mv -= 100u;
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
        /* Independent confirmation prevents a short glitch on one channel
           from masking a valid event on the other. CH1 wins a scan tie. */
        for (unsigned ch = 0; ch < CHANNELS; ++ch) {
            if (!(trigger_mask & (1u << ch))) continue;
            if (advance(&state[ch], mv(ring[pos * CHANNELS + ch]), limit_mv) != 2) continue;
            trigger_ch = ch;
            offset = (pos + 1u + FRAMES - POINTS) & (FRAMES - 1u);
            /* PA8 pulse brackets event service, excluding the next pre-window. */
            HAL_GPIO_WritePin(EVENT_LED_GPIO_Port, EVENT_LED_Pin, GPIO_PIN_SET);
            uint32_t before = HAL_GetTick();
            stop_capture();
            event();
            start_capture();
            pause_ms = HAL_GetTick() - before;
            HAL_GPIO_WritePin(EVENT_LED_GPIO_Port, EVENT_LED_Pin, GPIO_PIN_RESET);
            if (pause_ms > max_pause_ms) max_pause_ms = pause_ms;
            return;
        }
        pos = (pos + 1u) & (FRAMES - 1u);
        return;
    }
    if (__HAL_UART_GET_FLAG(&huart1, UART_FLAG_ORE)) __HAL_UART_CLEAR_OREFLAG(&huart1);
    if (!state[0].post && !state[1].post && __HAL_UART_GET_FLAG(&huart1, UART_FLAG_RXNE)) {
        uint8_t c;
        if (HAL_UART_Receive(&huart1, &c, 1, 0) == HAL_OK) command(c);
    } else if (storage && mode == 'b' && pos) {
        /* Only one short read per idle turn. Recheck DMA before doing more. */
        scan_next_slot();
    }
}
