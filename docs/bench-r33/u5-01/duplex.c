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

static HAL_StatusTypeDef fetch(uint8_t *command, unsigned len, uint8_t *out,
                               unsigned count, const char **stage)
{
    uint8_t tx[36], rx[36];
    *stage = "DUPLEX";
    if (len > sizeof tx || count > sizeof tx - len) return HAL_ERROR;
    memcpy(tx, command, len);
    memset(tx + len, 0xff, count);
    HAL_GPIO_WritePin(FLASH_CS_GPIO_Port, FLASH_CS_Pin, GPIO_PIN_RESET);
    HAL_StatusTypeDef rc = HAL_SPI_TransmitReceive(&hspi1, tx, rx, len + count, 30);
    HAL_GPIO_WritePin(FLASH_CS_GPIO_Port, FLASH_CS_Pin, GPIO_PIN_SET);
    if (rc == HAL_OK) memcpy(out, rx + len, count);
    return rc;
}

static void probe(char *line, size_t cap)
{
    uint8_t op = 0x9f, id[3], data[32];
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
    unsigned retries = 0;
    for (unsigned i=0; i<1024; ++i) {
        uint8_t read_cmd[] = {3, (uint8_t)(i >> 4), (uint8_t)(i << 4), 0};
        rc = fetch(read_cmd, 4, data, sizeof data, &stage);
        if (rc == HAL_OK) continue;
        ++retries;
        rc = fetch(read_cmd, 4, data, sizeof data, &stage);
        if (rc != HAL_OK) {
            snprintf(line, cap, "U5,HEADER_%s,EF4016,%u,%s\n", stage, i, reason(rc));
            return;
        }
    }
    snprintf(line, cap, "U5,READ_OK,EF4016,1024,%u\n", retries);
}

void App_Init(void)
{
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
