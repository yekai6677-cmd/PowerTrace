#include <stdint.h>
typedef int SPI_HandleTypeDef, UART_HandleTypeDef;
enum { HAL_OK, HAL_ERROR, GPIO_PIN_RESET, GPIO_PIN_SET };
#define FLASH_CS_GPIO_Port 1
#define FLASH_CS_Pin 16
void HAL_GPIO_WritePin(int,int,int);
int HAL_SPI_Transmit(int*,uint8_t*,int,int);
int HAL_SPI_Receive(int*,uint8_t*,int,int);
int HAL_UART_Receive(int*,uint8_t*,int,int);
int HAL_UART_Transmit(int*,uint8_t*,int,int);
uint32_t HAL_GetTick(void);
