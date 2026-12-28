/* U4 bench image. No erase. Last sector of W25Q32JV only. */
#include "main.h"
#include <stdio.h>
#include <string.h>
extern SPI_HandleTypeDef hspi1;
extern UART_HandleTypeDef huart1;

static unsigned pos;

static int spi(uint8_t op, unsigned off, uint8_t *buf, unsigned n)
{
    uint8_t cmd[]={op,0x3f,(uint8_t)(0xf0 | (off>>8)),(uint8_t)off};
    if(op==2 && (off>=3200 || off%32 || n!=32)) return 0;
    if(off>=4096 || n>4096-off) return 0;
    HAL_GPIO_WritePin(FLASH_CS_GPIO_Port,FLASH_CS_Pin,GPIO_PIN_RESET);
    int ok=HAL_SPI_Transmit(&hspi1,cmd,(op==3 || op==2)?4:1,20)==HAL_OK;
    if(ok && op==2){
        ok=HAL_SPI_Transmit(&hspi1,buf,n,20)==HAL_OK;
    }else if(ok && n){
        memset(buf,0xff,n);
        ok=HAL_SPI_Receive(&hspi1,buf,n,20)==HAL_OK;
    }
    HAL_GPIO_WritePin(FLASH_CS_GPIO_Port,FLASH_CS_Pin,GPIO_PIN_SET);
    return ok;
}

static int program(unsigned off, uint8_t *data)
{
    uint8_t sr;
    if(!spi(6,0,NULL,0) || !spi(5,0,&sr,1) || (sr&3)!=2 ||
       !spi(2,off,data,32)) return 0;
    uint32_t start=HAL_GetTick();
    do {
        if(!spi(5,0,&sr,1)) return 0;
        if(!(sr&1)) return !(sr&2);
    } while(HAL_GetTick()-start<100);
    return 0;
}

static char result[48];
static const char *run(int write)
{
    uint32_t crc=0xffffffffu;
    uint8_t data[32], actual[32];
    for(unsigned i=0;i<100;i++){
        unsigned off=i*32;
        for(unsigned j=0;j<32;j++) data[j]=(uint8_t)((off+j)*37+i*13+91);
        if(write && !program(off,data)) return "PROGRAM";
        if(!spi(3,off,actual,32)) return "READ";
        if(memcmp(data,actual,32)){
            snprintf(result,sizeof result,"MISMATCH,%u",i+1);
            return result;
        }
        for(unsigned j=0;j<32;j++){
            crc^=actual[j];
            for(unsigned bit=0;bit<8;bit++) crc=(crc>>1)^((crc&1)?0xedb88320u:0u);
        }
    }
    crc=~crc;
    if(crc!=0xe4e64859u) return "CRC";
    snprintf(result,sizeof result,"%s,100,%08lX",write?"WRITE":"VERIFY",(unsigned long)crc);
    return result;
}

static const char *probe(int cmd, uint8_t *id)
{
    uint8_t sr, buf[128];
    if(!spi(0x9f,0,id,3)) return "ID_IO";
    if(id[0]!=0xef || id[1]!=0x40 || id[2]!=0x16) return "ID";
    if(!spi(5,0,&sr,1) || (sr&3)) return "STATUS";
    if(cmd=='V') return run(0);
    for(unsigned i=0;i<4096;i+=sizeof buf){
        if(!spi(3,i,buf,sizeof buf)) return "IO";
        for(unsigned j=0;j<sizeof buf;j++) if(buf[j]!=255) return "USED";
    }
    return cmd=='W'?run(1):"BLANK";
}

void App_Init(void)
{
    pos=0;
    HAL_GPIO_WritePin(FLASH_CS_GPIO_Port,FLASH_CS_Pin,GPIO_PIN_SET);
}

void App_Run(void)
{
    static const char key[]="WRITE100\n";
    uint8_t c,id[3]={0};
    if(HAL_UART_Receive(&huart1,&c,1,200)!=HAL_OK){pos=0;return;}
    if(pos || (c!='?' && c!='V')){
        if(c!=key[pos]){pos=0;return;}
        if(++pos<sizeof key-1) return;
        pos=0;
        c='W';
    }
    const char *status=probe(c,id);
    char line[96];
    snprintf(line,sizeof line,"%02X%02X%02X,%s\n",(unsigned)id[0],(unsigned)id[1],(unsigned)id[2],status);
    HAL_UART_Transmit(&huart1,(uint8_t*)line,strlen(line),100);
}
