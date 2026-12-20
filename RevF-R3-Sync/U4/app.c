/* Rev F R3, based on Rev F R2.1.1. STM32G030C8, HSI16, TIM3 -> ADC1 -> DMA1. */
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
static uint32_t pos, offset, limit_mv[2] = {4500,4500};
static Detector state[CHANNELS];
static unsigned trigger_mask = 1, trigger_ch; /* bitmask and zero-based winning index */
/* One UART writer. Status lines fit even with all uint32_t counters at max. */
static uint8_t out[192];
static unsigned used, sent;
static uint32_t tx_started, tx_errors;
#ifndef PT_TX_READY
#define PT_TX_READY() __HAL_UART_GET_FLAG(&huart1, UART_FLAG_TXE)
#define PT_TX_BYTE(p) (huart1.Instance->TDR = *(p))
#endif

static void poll_tx(void)
{
    if (HAL_GetTick() - tx_started >= 40u) {
        ++tx_errors;
        used = sent = 0;
    } else if (sent < used && PT_TX_READY()) {
        PT_TX_BYTE(&out[sent]);
        if (++sent == used) used = sent = 0;
    }
}
static volatile uint8_t dma_error;
static uint8_t mode = 'd';  /* deferred by default, b = burst, l = live PT1 */
static uint32_t pause_ms, max_pause_ms, overruns;

static void flush(void)
{
    if (used) {
        if (HAL_UART_Transmit(&huart1, out + sent, (uint16_t)(used - sent), 40) != HAL_OK) {
            ++tx_errors;
        }
        used = sent = 0;
    }
}

static void put_byte(char c)
{
    if (!used) tx_started = HAL_GetTick();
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

typedef struct { uint32_t edge, lag; } Link;
static Link pending_link[CHANNELS], last_link;
static uint32_t linked, last_event;

static void emit_link(uint32_t event_id, Link link)
{
    if (!link.edge) return;
    text("PAIR,"); number(event_id); put_byte(','); number(link.edge);
    put_byte(','); number(link.lag); put_byte('\n');
}

#include "journal.h"

void HAL_ADC_ErrorCallback(ADC_HandleTypeDef *adc)
{
    if (adc == &hadc1) dma_error = 1;
}

/* PB12 is the only enabled line on EXTI4_15 in this project. The interrupt
 * stays enabled while the timer is stopped for Flash, commands or PT1. */
static volatile uint32_t edges, stopped_edges;
static volatile uint8_t sampling, fresh;
static volatile uint32_t edge_ms, edge_head;

void EXTI4_15_IRQHandler(void)
{
    HAL_GPIO_EXTI_IRQHandler(GPIO_PIN_12);
}

void HAL_GPIO_EXTI_Falling_Callback(uint16_t pin)
{
    if (pin != GPIO_PIN_12) return;
    ++edges;
    if (!sampling) {
        ++stopped_edges;
        return;
    }
    uint32_t left = __HAL_DMA_GET_COUNTER(hadc1.DMA_Handle);
    edge_head = ((FRAMES * CHANNELS - left) / CHANNELS) & (FRAMES - 1u);
    edge_ms = HAL_GetTick();
    fresh = 1;
}

/* Associate at the first low sample, not 800 scans later. No ADC trigger
 * comes from EXTI. The tick guard rejects aliasing after a DMA ring wrap. */
static Link at_first_low(void)
{
    uint32_t mask = __get_PRIMASK();
    __disable_irq();
    uint32_t id = edges, stamp = edge_ms, head_at_edge = edge_head;
    unsigned low = fresh && HAL_GPIO_ReadPin(GPIOB, GPIO_PIN_12) == GPIO_PIN_RESET;
    __set_PRIMASK(mask);
    unsigned lag = (pos + FRAMES - head_at_edge) & (FRAMES - 1u);
    if (low && id && lag < 10u && HAL_GetTick() - stamp <= 3u)
        return (Link){id, lag};
    return (Link){0, 0};
}

static void sync_init(void)
{
    GPIO_InitTypeDef pin = {0};
    __HAL_RCC_GPIOB_CLK_ENABLE();
    pin.Pin = GPIO_PIN_12;
    pin.Mode = GPIO_MODE_IT_FALLING;
    pin.Pull = GPIO_NOPULL;
    HAL_GPIO_Init(GPIOB, &pin);
    __HAL_GPIO_EXTI_CLEAR_FALLING_IT(GPIO_PIN_12);
    HAL_NVIC_SetPriority(EXTI4_15_IRQn, 1, 0);
    HAL_NVIC_EnableIRQ(EXTI4_15_IRQn);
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
    sampling = 1;
}

static void stop_capture(void)
{
    sampling = 0;
    fresh = 0;
    if (HAL_TIM_Base_Stop(&htim3) != HAL_OK ||
        HAL_ADC_Stop_DMA(&hadc1) != HAL_OK) Error_Handler();
}

static void event(void)
{
    if (++latest == 0) latest = 1;
    cursor = latest;
    last_event = latest;
    last_link = pending_link[trigger_ch];
    if (last_link.edge) ++linked;
    last_erase_ms = 0;
    unsigned low = 0, minima[2] = {65535u, 65535u};
    for (unsigned i = 0; i < POINTS; ++i) {
        unsigned base = ((offset + i) % FRAMES) * CHANNELS;
        for (unsigned ch = 0; ch < CHANNELS; ++ch) {
            unsigned v = mv(ring[base + ch]);
            ring[base + ch] = (uint16_t)v;
            if (i < PRE) continue;
            if (v < minima[ch]) minima[ch] = v;
            if (ch == trigger_ch && low == i - PRE && v < limit_mv[trigger_ch]) ++low;
        }
    }
    if (storage && !journal_write(limit_mv[trigger_ch])) {
        storage = 0;
        text("PT RAM ONLY\n");
    }
    if (!storage || mode == 'l') {
        /* With no durable copy this is our only opportunity to export. */
        transmit(0, limit_mv[trigger_ch]);
    } else {
        text("SAVED,"); number(latest); put_byte(','); number(minima[0]);
        put_byte(','); number(minima[1]); put_byte(','); number(low * 100u);
        if (low == POINTS - PRE) put_byte('+');
        put_byte(','); number(trigger_ch + 1u);
        /* Leave the complete SAVED line for poll_tx after TIM3 is running. */
        put_byte('\n');
        emit_link(latest, last_link);
    }
}

void App_Init(void)
{
    sync_init();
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

static void field(uint32_t n)
{
    put_byte(','); number(n);
}

/* Snapshot only. Never restart the detector on an observer request. */
static void query(uint8_t cmd)
{
    if (cmd == 'y') {
        uint32_t mask = __get_PRIMASK();
        __disable_irq();
        unsigned high = HAL_GPIO_ReadPin(GPIOB, GPIO_PIN_12) == GPIO_PIN_SET;
        uint32_t seen = edges, paused = stopped_edges;
        __set_PRIMASK(mask);
        text("SYNC,"); number(high); field(seen); field(paused);
        field(linked); field(last_event); field(last_link.edge); field(last_link.lag);
        put_byte('\n');
        return;
    }
    if (cmd == 's') {
        text("STAT,"); put_byte((char)mode); put_byte(','); number(latest);
        put_byte(','); number(pause_ms); put_byte(','); number(max_pause_ms);
        put_byte(','); number(overruns); put_byte(','); number(storage != 0);
        put_byte(','); number(trigger_mask);
        put_byte(','); number(tx_errors);
        put_byte('\n');
        return;
    }
    unsigned armed = 0, pending = 0;
    for (unsigned ch = 0; ch < CHANNELS; ++ch) {
        if (state[ch].post) pending |= 1u << ch;
        else if (state[ch].armed) armed |= 1u << ch;
    }
    text("R21,"); number(trigger_mask); field(armed); field(pending);
    field(limit_mv[0]); field(limit_mv[1]); put_byte(','); put_byte((char)mode);
    field(scanned <= SECTOR_BYTES ? scanned : 0);
    field(pre_hits); field(pre_misses); field(erase_count);
    field(pause_ms); field(max_pause_ms); field(overruns); field(latest);
    field(storage != 0); field(tx_errors); field(last_erase_ms); field(scan_errors); put_byte('\n');
}

static void command(uint8_t cmd)
{
    if (cmd != 'r' && cmd != '<' && cmd != '+' && cmd != '-' && cmd != '?' &&
        cmd != '1' && cmd != '2' && cmd != 'a' && cmd != 'v' &&
        cmd != 'l' && cmd != 'b' && cmd != 'd') return;
    stop_capture();
    if (cmd == 'v') {
        dc_snapshot();
    } else if (cmd == '1' || cmd == '2' || cmd == 'a') {
        trigger_mask = cmd == 'a' ? 3u : (unsigned)(cmd - '0');
        text("ARM,"); number(trigger_mask); put_byte('\n');
    } else if (cmd == 'b' || cmd == 'l' || cmd == 'd') {
        mode = cmd;
        text("MODE,"); put_byte((char)mode); put_byte('\n');
    } else if (cmd == 'r' || cmd == '<') {
        if (cmd == 'r') cursor = latest;
        else if (cursor) --cursor;
        transmit(1, limit_mv[0]);
    } else {
        for (unsigned i = 0; i < CHANNELS; ++i) {
            if (cmd == '+') limit_mv[i] = limit_mv[i] > 11800 ? 11900 : limit_mv[i] + 100;
            if (cmd == '-') limit_mv[i] = limit_mv[i] < 200 ? 100 : limit_mv[i] - 100;
        }
        text("LIMIT,"); number(limit_mv[0]);
        if (limit_mv[0] != limit_mv[1]) field(limit_mv[1]);
        put_byte('\n');
    }
    flush();
    start_capture();
}

/* '!' + ten A..P nibbles + LF. None of the payload letters is a legacy
 * command. Apply the pair only after the full frame and XOR check. */
static unsigned receiving;
static uint32_t rx_start;
static uint8_t limits_frame[5];

static void receive_byte(uint8_t c)
{
    if (c == '!') {
        receiving = 1;
        rx_start = HAL_GetTick();
        memset(limits_frame, 0, sizeof limits_frame);
        return;
    }
    if (receiving) {
        if (c != '\n') {
            if (c < 'A' || c > 'P' || receiving > 10) {
                receiving = 12; /* discard through LF */
            } else {
                unsigned i = (receiving - 1u) / 2u;
                limits_frame[i] = (uint8_t)((limits_frame[i] << 4) | (c - 'A'));
                ++receiving;
            }
            return;
        }
        unsigned n = receiving;
        receiving = 0;
        const uint8_t *f = limits_frame;
        unsigned first = (f[0] << 8) | f[1], second = (f[2] << 8) | f[3];
        if (n != 11 || (f[0] ^ f[1] ^ f[2] ^ f[3]) != f[4] ||
            first < 100 || second < 100 || first > 11900 || second > 11900) {
            text("SETERR\n");
        } else if (state[0].post || state[1].post) {
            text("BUSY\n");
        } else {
            limit_mv[0] = first;
            limit_mv[1] = second;
            memset(state, 0, sizeof state);
            text("SET,"); number(first); field(second); put_byte('\n');
        }
    } else if (c == 'q' || c == 's' || c == 'y') query(c);
    else if (!state[0].post && !state[1].post) command(c);
    else text("BUSY\n");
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
        flush();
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
            int step = advance(&state[ch], mv(ring[pos * CHANNELS + ch]), limit_mv[ch]);
            if (step == 1) pending_link[ch] = at_first_low();
            if (step != 2) continue;
            trigger_ch = ch;
            offset = (pos + 1u + FRAMES - POINTS) & (FRAMES - 1u);
            /* PA8 pulse brackets event service, excluding the next pre-window. */
            HAL_GPIO_WritePin(EVENT_LED_GPIO_Port, EVENT_LED_Pin, GPIO_PIN_SET);
            uint32_t before = HAL_GetTick();
            stop_capture();
            flush(); /* Finish any preceding partial status line first. */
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
    if (__HAL_UART_GET_FLAG(&huart1, UART_FLAG_ORE)) {
        __HAL_UART_CLEAR_OREFLAG(&huart1);
        if (receiving) receiving = 12;
    }
    if (receiving && HAL_GetTick() - rx_start > 300u && !used) {
        receiving = 0;
        text("SETERR\n");
    }
    if (used) {
        poll_tx();
    } else if (__HAL_UART_GET_FLAG(&huart1, UART_FLAG_RXNE)) {
        uint8_t c;
        if (HAL_UART_Receive(&huart1, &c, 1, 0) == HAL_OK) {
            receive_byte(c);
        }
    } else if (!receiving && storage && mode == 'b' && pos) {
        /* Only one short read per idle turn. Recheck DMA before doing more. */
        scan_next_slot();
    }
}
