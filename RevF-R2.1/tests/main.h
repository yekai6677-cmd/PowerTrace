/* Exercise the unchanged R2 HAL boundary and monitor acquisition interruptions. */
#include "../../RevF-R2/tests/main.h"
static unsigned stops;
#undef HAL_TIM_Base_Stop
#define HAL_TIM_Base_Stop(a) (++stops, active=0, 0)

static unsigned async_tx, busy_uart, extra_ms;
#ifndef BASELINE_R1
#define PT_TX_READY() (!busy_uart)
#define PT_TX_BYTE(p) ((void)++async_tx, (void)emit((p),1))

#endif
/* Only an artificial erase duration, to check tick accounting. */
#undef HAL_GetTick
#define HAL_GetTick() (erases * 47u + extra_ms)
/* Fail reads of a selected NOR byte address at the HAL boundary. */
static unsigned faulty_address, reads_to_fail;
static int read_nor(int *h,uint8_t *b,unsigned n,int timeout){
    if (opcode==3 && addr==faulty_address && reads_to_fail) {
        --reads_to_fail;
        return 1;
    }
    return HAL_SPI_Receive(h,b,n,timeout);
}
#define HAL_SPI_Receive read_nor

/* Cut power while programming the header of the newest record. */
static int cut_header;
static int write_nor(int *h, uint8_t *b, unsigned n, int timeout){
    if (cut_header && opcode==2 && addr>=12288 && addr<12320) {
        unsigned off=addr-12288;
        if (cut_header==1 || (cut_header==2 && !off)) {
            unsigned written=cut_header==1 ? 20-off : 2;
            assert(written<=n);
            HAL_SPI_Transmit(h,b,written,timeout);
            return 1;
        }
    }
    return HAL_SPI_Transmit(h,b,n,timeout);
}
#define HAL_SPI_Transmit write_nor
