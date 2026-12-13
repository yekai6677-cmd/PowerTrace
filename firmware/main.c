#include "board.h"
#include "display.h"
#ifndef THRESHOLD_MV
#define THRESHOLD_MV 4500
#endif
#ifndef VREF_MV
#define VREF_MV 3300
#endif
#define FRAMES 1024u
static volatile uint16_t ring[FRAMES*CHANNELS];
static unsigned offset,limit=THRESHOLD_MV;
void tick(void){ticks++;}
static void tx(char c){
    while(!(USART1->ISR&USART_ISR_TXE_TXFNF)){}
    USART1->TDR=c;
}
static void puts_serial(const char *s){while(*s)tx(*s++);}
static void number(unsigned n){if(n>=10)number(n/10);tx('0'+n%10);}
static unsigned mv(unsigned code){return (code*VREF_MV*43u+20475)/40950u;}
static unsigned sample(unsigned i){
    return mv(ring[(offset*CHANNELS+i)%(FRAMES*CHANNELS)]);
}
#include "storage.h"
static void init_adc(void){
    RCC->AHBENR|=RCC_AHBENR_DMA1EN;
    RCC->APBENR1|=RCC_APBENR1_TIM3EN;
    RCC->APBENR2|=RCC_APBENR2_ADCEN;
    (void)RCC->APBENR2;
    TIM3->PSC=0;TIM3->ARR=1599;
    TIM3->EGR=TIM_EGR_UG;
    TIM3->CR2=TIM_CR2_MMS_1;
    mode(GPIOA,0,3);
#if CHANNELS==2
    mode(GPIOA,1,3);
#endif
    ADC1->CFGR2=ADC_CFGR2_CKMODE_0;
    ADC1->CR=ADC_CR_ADVREGEN;
    uint32_t t=ticks;while(ticks-t<2){}
    ADC1->CR|=ADC_CR_ADCAL;
    while(ADC1->CR&ADC_CR_ADCAL){}
    for(volatile int i=0;i<32;i++)__NOP();
    ADC1->CFGR1=ADC_CFGR1_EXTSEL_1|ADC_CFGR1_EXTSEL_0|ADC_CFGR1_EXTEN_0|
                 ADC_CFGR1_DMAEN|ADC_CFGR1_DMACFG|ADC_CFGR1_OVRMOD;
    ADC1->SMPR=ADC_SMPR_SMP1_2|ADC_SMPR_SMP1_0;
    ADC1->CHSELR=(1u<<CHANNELS)-1;
    while(!(ADC1->ISR&ADC_ISR_CCRDY)){}
    ADC1->ISR=ADC_ISR_CCRDY|ADC_ISR_ADRDY;
    ADC1->CR|=ADC_CR_ADEN;
    while(!(ADC1->ISR&ADC_ISR_ADRDY)){}
    DMAMUX1_Channel0->CCR=5;
    DMA1_Channel1->CPAR=(uint32_t)&ADC1->DR;
    DMA1_Channel1->CMAR=(uint32_t)ring;
    DMA1_Channel1->CNDTR=FRAMES*CHANNELS;
    DMA1_Channel1->CCR=DMA_CCR_MINC|DMA_CCR_PSIZE_0|DMA_CCR_MSIZE_0|DMA_CCR_CIRC|DMA_CCR_EN;
    ADC1->CR|=ADC_CR_ADSTART;
}
static unsigned head(void){
    return ((FRAMES*CHANNELS-DMA1_Channel1->CNDTR)/CHANNELS)&(FRAMES-1);
}
static void event(void){
    pin(8,1);
    ++latest;cursor=latest;
    unsigned low=0,mins[2]={65535,65535};
    for(unsigned i=200;i<1000;i++){
        for(int ch=0;ch<CHANNELS;ch++){
            unsigned v=sample(i*CHANNELS+ch);
            if(v<mins[ch])mins[ch]=v;
        }
        if(low==i-200&&sample(i*CHANNELS)<limit)low++;
    }
    if(storage&&!save(limit))storage=0;
    row(0,storage?"ID    ":"RAM   ",latest,"");
    row(2,"MIN1  ",mins[0]," MV");
    row(4,"TIME  ",100*low,low==800?" US+":" US");
#if CHANNELS==2
    row(6,"MIN2  ",mins[1]," MV");
#endif
    transmit(0,limit);
    pin(8,0);
}
int main(void){
    SysTick_Config(16000);
    mode(GPIOA,8,1);
    RCC->APBENR2|=RCC_APBENR2_USART1EN;
    GPIOA->AFR[1]=(GPIOA->AFR[1]&~0xff0u)|0x110;
    mode(GPIOA,9,2);mode(GPIOA,10,2);
    USART1->BRR=139;
    USART1->CR1=USART_CR1_RE|USART_CR1_TE|USART_CR1_UE;
    while(ticks<100){}
    init_log();oled_init();init_adc();
    row(0,storage?"ID    ":"RAM   ",latest,"");
    row(2,"LIMIT ",limit," MV");
    puts_serial(storage?"PT READY\n":"PT RAM ONLY\n");
    for(;;){
        unsigned pos=head(),valid=0,armed=0,post=0,high=0;
        TIM3->CR1=TIM_CR1_CEN;
        for(;;){
            if(pos!=head()){
                unsigned x=mv(ring[pos*CHANNELS]);
                if(valid<200)valid++;
                if(!post){
                    if(x>=limit+60){if(++high>=10&&valid>=200)armed=1;}
                    else high=0;
                    if(armed&&x<limit){offset=(pos+FRAMES-200)&(FRAMES-1);post=1;}
                }else if(post<3&&x>=limit){armed=0;post=0;}
                else if(++post==800){
                    TIM3->CR1=0;
                    if(!(ADC1->ISR&ADC_ISR_OVR))event();
                    else {ADC1->ISR=ADC_ISR_OVR;puts_serial("OVERRUN\n");}
                    break;
                }
                pos=(pos+1)&(FRAMES-1);
            }else if(!post&&(USART1->ISR&USART_ISR_RXNE_RXFNE)){
                char cmd=USART1->RDR;
                if(cmd!='r'&&cmd!='<'&&cmd!='+'&&cmd!='-'&&cmd!='?')continue;
                TIM3->CR1=0;
                if(cmd=='r'||cmd=='<'){
                    if(cmd=='r')cursor=latest;
                    else if(cursor)cursor--;
                    transmit(1,limit);
                }else{
                    if(cmd=='+'&&limit<11900)limit+=100;
                    if(cmd=='-'&&limit>100)limit-=100;
                    row(2,"LIMIT ",limit," MV");
                    puts_serial("LIMIT,");number(limit);tx('\n');
                }
                break;
            }
        }
    }
}
