/* Standalone U4 service image. Only RDID and READ are issued to U5. */
#include "main.h"
#include <stdio.h>
#include <string.h>

extern SPI_HandleTypeDef hspi1;
extern UART_HandleTypeDef huart1;

static unsigned mismatch;
static void settle(void)
{
    for (volatile unsigned i=0;i<12;i++) __NOP();
    mismatch |= (GPIOA->IDR ^ GPIOA->ODR) & 0xb0;
}

static uint8_t shift(uint8_t x)
{
    uint8_t r=0;
    for (unsigned mask=128; mask; mask>>=1) {
        HAL_GPIO_WritePin(GPIOA, GPIO_PIN_7, (x & mask) ? GPIO_PIN_SET : GPIO_PIN_RESET);
        settle();
        HAL_GPIO_WritePin(GPIOA, GPIO_PIN_5, GPIO_PIN_SET);
        settle();
        r=(uint8_t)((r<<1) | (HAL_GPIO_ReadPin(GPIOA,GPIO_PIN_6)==GPIO_PIN_SET));
        HAL_GPIO_WritePin(GPIOA, GPIO_PIN_5, GPIO_PIN_RESET);
    }
    return r;
}


static void probe(char *line, size_t cap)
{
    unsigned id[4]={0}, idle[2];
    GPIO_InitTypeDef cfg={0};
    cfg.Pin=GPIO_PIN_6;
    cfg.Mode=GPIO_MODE_INPUT;
    mismatch=0;
    for(unsigned i=0;i<4;i++) {
        cfg.Pull=i<2?GPIO_PULLDOWN:GPIO_PULLUP;
        HAL_GPIO_Init(GPIOA,&cfg);
        HAL_Delay(1);
        if(!(i&1)) idle[i/2]=HAL_GPIO_ReadPin(GPIOA,GPIO_PIN_6);
        HAL_GPIO_WritePin(FLASH_CS_GPIO_Port,FLASH_CS_Pin,GPIO_PIN_RESET);
        shift(0x9f);
        for(unsigned j=0;j<3;j++) id[i]=(id[i]<<8)|shift(i&1?255:0);
        HAL_GPIO_WritePin(FLASH_CS_GPIO_Port,FLASH_CS_Pin,GPIO_PIN_SET);
        settle();
    }
    cfg.Pull=GPIO_NOPULL;
    HAL_GPIO_Init(GPIOA,&cfg);
    snprintf(line, cap,"U5,DN,%u,%06X,%06X,UP,%u,%06X,%06X,XOR,%02X\n",
        idle[0],id[0],id[1],idle[1],id[2],id[3],mismatch);
}

void App_Init(void)
{
    __HAL_SPI_DISABLE(&hspi1);
    GPIO_InitTypeDef cfg={0};
    cfg.Pin=GPIO_PIN_6;
    cfg.Mode=GPIO_MODE_INPUT;
    cfg.Pull=GPIO_NOPULL;
    HAL_GPIO_Init(GPIOA,&cfg);
    HAL_GPIO_WritePin(GPIOA, GPIO_PIN_5 | GPIO_PIN_7, GPIO_PIN_RESET);
    cfg.Pin=GPIO_PIN_5 | GPIO_PIN_7;
    cfg.Mode=GPIO_MODE_OUTPUT_PP;
    cfg.Speed=GPIO_SPEED_FREQ_LOW;
    HAL_GPIO_Init(GPIOA,&cfg);
    HAL_GPIO_WritePin(FLASH_CS_GPIO_Port, FLASH_CS_Pin, GPIO_PIN_SET);
}

void App_Run(void)
{
    uint8_t c;
    if (HAL_UART_Receive(&huart1, &c, 1, 100) != HAL_OK || c!='?') return;
    char line[80];
    probe(line, sizeof line);
    HAL_UART_Transmit(&huart1, (uint8_t *)line, strlen(line), 100);
}
