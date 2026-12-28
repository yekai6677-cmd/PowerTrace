#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef int SPI_HandleTypeDef, UART_HandleTypeDef, HAL_StatusTypeDef;
enum { HAL_OK, HAL_ERROR, HAL_BUSY, HAL_TIMEOUT, GPIO_PIN_SET, GPIO_PIN_RESET };
#define FLASH_CS_GPIO_Port 1
#define FLASH_CS_Pin 16
SPI_HandleTypeDef hspi1;
UART_HandleTypeDef huart1;
static unsigned scenario, slot, cmd, selected, reads;
static char reply[128];
void HAL_GPIO_WritePin(int port,int pin,int state) {
    assert(port==1 && pin==16);
    selected=state==GPIO_PIN_RESET;
}
int HAL_SPI_Transmit(int *bus,uint8_t *b,int n,int timeout) {
    assert(bus==&hspi1 && selected && timeout>0);
    cmd=b[0];
    assert((cmd==0x9f && n==1) || (cmd==3 && n==4));
    if(cmd==3){
        slot=(b[1]*65536u+b[2]*256u+b[3])/4096;
        assert(b[3]==0 && !(b[2]&15) && slot<1024);
    }
    return HAL_OK;
}
int HAL_SPI_Receive(int *bus,uint8_t *b,int n,int timeout) {
    assert(bus==&hspi1 && selected && timeout>0);
    if(cmd==0x9f){
        assert(n==3);
        if(scenario==1) return HAL_TIMEOUT;
        b[0]=0xef; b[1]=scenario==2?0x70:0x40; b[2]=0x16;
    }else{
        assert(n==32); ++reads;
        if(scenario==3 && slot==17) return HAL_ERROR;
        memset(b,255,n);
    }
    return HAL_OK;
}
int HAL_UART_Receive(int *bus,uint8_t *b,int n,int timeout) {
    assert(bus==&huart1 && n==1 && timeout>0);
    *b='?'; return HAL_OK;
}
int HAL_UART_Transmit(int *bus,uint8_t *b,int n,int timeout) {
    assert(bus==&huart1 && timeout>0 && n>0 && n<(int)sizeof reply);
    memcpy(reply,b,n); reply[n]=0; return HAL_OK;
}
