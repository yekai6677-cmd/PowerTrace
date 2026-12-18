/* Desktop-only HAL shim. No timing or analogue model. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef BASELINE_R1
typedef int I2C_HandleTypeDef;
I2C_HandleTypeDef hi2c1;
#define HAL_I2C_IsDeviceReady(a,b,c,d) 0
#define HAL_I2C_Master_Transmit(a,b,c,d,e) ((void)(c),(void)(d),0)
#endif
typedef int ADC_HandleTypeDef, SPI_HandleTypeDef;
typedef int TIM_HandleTypeDef, UART_HandleTypeDef, GPIO_PinState, HAL_StatusTypeDef;
ADC_HandleTypeDef hadc1;
SPI_HandleTypeDef hspi1;
TIM_HandleTypeDef htim3;
UART_HandleTypeDef huart1;
enum { HAL_OK=0, GPIO_PIN_RESET=0, GPIO_PIN_SET=1, FLASH_CS_GPIO_Port=2,
       EVENT_LED_GPIO_Port, FLASH_CS_Pin, EVENT_LED_Pin };
static unsigned dma_left, active, erases, opcode, addr, enabled, fail;
static uint8_t nor[4194304];
static char uart[18000];
static unsigned len, stopped_reads, idle_reads, led_edges;
static uint16_t *dma;
static uint8_t rx;
enum {UART_FLAG_ORE=1, UART_FLAG_RXNE};
#define __HAL_DMA_GET_COUNTER(x) dma_left
#define __HAL_ADC_CLEAR_FLAG(a,b) ((void)0)
#define __HAL_TIM_SET_COUNTER(a,b) ((void)0)
#define __HAL_ADC_GET_FLAG(a,b) 0
#define __HAL_UART_GET_FLAG(a,b) ((b)==UART_FLAG_RXNE && rx!=0)
#define __HAL_UART_CLEAR_OREFLAG(a) ((void)0)
#define HAL_UART_Receive(a,b,c,d) ((*(b)=rx),rx=0,0)
#define HAL_GetTick() 0u
#define HAL_Delay(a) ((void)0)
#define HAL_ADCEx_Calibration_Start(a) 0
#define HAL_ADC_Start_DMA(a,b,c) (dma=(uint16_t *)(b),dma_left=(c),0)
#define HAL_ADC_Stop_DMA(a) 0
#define HAL_TIM_Base_Start(a) ((active=1),0)
#define HAL_TIM_Base_Stop(a) ((active=0),0)
#define Error_Handler() abort()
#define HAL_UART_Transmit(a,b,c,d) emit(b,c)
static int emit(const void *buf,unsigned n){
    assert(len+n<sizeof uart);
    memcpy(uart+len,buf,n); len+=n; uart[len]=0; return 0;
}
static void HAL_GPIO_WritePin(int port,int pin,int value){
    (void)pin;
    if(port==FLASH_CS_GPIO_Port && !value) opcode=0;
#ifndef BASELINE_R1
    if(port==EVENT_LED_GPIO_Port){
        assert(active); /* Both edges bracket stop/restart. */
        assert(value == (int)(!(led_edges % 2)));
        ++led_edges;
    }
#endif
}
static int HAL_SPI_Transmit(int *h,uint8_t *b,unsigned n,int timeout){
    (void)h; (void)timeout;
    if(!opcode){
        opcode=b[0];
        if(n==4) addr=((unsigned)b[1]<<16)|(b[2]<<8)|b[3];
        assert(addr<sizeof nor);
        if(opcode==6) enabled=2;
        if(opcode==0x20){
            assert(enabled && addr%4096==0 && !active);
            memset(nor+addr,255,4096); enabled=0; ++erases;
        }
        return 0;
    }
    assert(opcode==2 && enabled && n+addr%256<=256);
    enabled=0;
    if(fail) return 1;
    for(unsigned i=0;i<n;i++) nor[addr+i]&=b[i];
    return 0;
}
static int HAL_SPI_Receive(int *h,uint8_t *b,unsigned n,int timeout){
    (void)h; (void)timeout;
    if(opcode==3){
        assert(addr+n<=sizeof nor);
        if(active) idle_reads+=n;
        else stopped_reads+=n;
        memcpy(b,nor+addr,n);
    }
    else if(opcode==5) b[0]=(uint8_t)enabled;
    else { assert(opcode==0x9f); b[0]=0xef; b[1]=0x40; b[2]=0x16; }
    return 0;
}
