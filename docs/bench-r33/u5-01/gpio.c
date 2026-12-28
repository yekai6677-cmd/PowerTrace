/* Standalone U4 service image. Only RDID and READ are issued to U5. */
#include "main.h"
#include <stdio.h>
#include <string.h>

extern SPI_HandleTypeDef hspi1;
extern UART_HandleTypeDef huart1;

static const char *reason(HAL_StatusTypeDef rc)
{
    if (rc == HAL_TIMEOUT) return "TIMEOUT";
    if (rc == HAL_BUSY) return "BUSY";
    return "ERROR";
}

static void settle(void)
{
    for (volatile unsigned i=0;i<3;i++) __NOP();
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

static HAL_StatusTypeDef fetch(uint8_t *command, unsigned len, uint8_t *out,
                               unsigned count, const char **stage)
{
    *stage="GPIO";
    if (!((len==1 && command[0]==0x9f) || (len==4 && command[0]==3))) return HAL_ERROR;
    HAL_GPIO_WritePin(FLASH_CS_GPIO_Port, FLASH_CS_Pin, GPIO_PIN_RESET);
    for(unsigned j=0;j<len;j++) shift(command[j]);
    for(unsigned j=0;j<count;j++) out[j]=shift(0xff);
    HAL_GPIO_WritePin(FLASH_CS_GPIO_Port, FLASH_CS_Pin, GPIO_PIN_SET);
    return HAL_OK;
}

static void probe(char *line, size_t cap)
{
    uint8_t op = 0x9f, id[3];
    const char *stage;
    HAL_StatusTypeDef rc = fetch(&op, 1, id, 3, &stage);
    if (rc != HAL_OK) {
        snprintf(line, cap, "U5,ID_%s,%s\n", stage, reason(rc));
        return;
    }
    if (id[0]!=0xef || id[1]!=0x40 || id[2]!=0x16) {
        snprintf(line, cap, "U5,ID_MISMATCH,%02X%02X%02X\n",
                 (unsigned)id[0], (unsigned)id[1], (unsigned)id[2]);
        return;
    }
    snprintf(line, cap, "U5,GPIO_ID,EF4016\n");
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
