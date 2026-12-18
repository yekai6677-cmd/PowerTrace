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

/* Fail one operation in sector 3, then boot a new process from the NOR bytes. */
enum Fault { NONE, HEADER, MAGIC_PART, PAYLOAD, BEFORE_MAGIC, AFTER_MAGIC, ERASE };
static enum Fault fault;
static int write_nor(int *h, uint8_t *b, unsigned n, int timeout){
    if (fault==ERASE && !opcode && n==4 && b[0]==0x20 &&
        b[1]==0 && b[2]==0x30 && b[3]==0) {
        memset(nor+12288,255,512);  /* one possible incomplete erase */
        return 1;
    }
    if (opcode==2 && addr>=12288 && addr<16384) {
        unsigned off=addr-12288;
        if (fault==BEFORE_MAGIC && !off) return 1;
        if (fault==AFTER_MAGIC && !off) {
            faulty_address=addr;
            reads_to_fail=1;  /* commit completes, confirming read fails */
        }
        if ((fault==HEADER && off==4) || (fault==MAGIC_PART && !off) ||
            (fault==PAYLOAD && off==256)) {
            unsigned written=fault==MAGIC_PART ? 2 : 16;
            assert(written<=n);
            HAL_SPI_Transmit(h,b,written,timeout);
            return 1;
        }
    }
    return HAL_SPI_Transmit(h,b,n,timeout);
}
#define HAL_SPI_Transmit write_nor
