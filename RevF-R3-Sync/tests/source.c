/* Separate translation units let both real applications run in one process. */
#define htim3 source_timer
#define App_Init source_boot
#define App_Run source_poll
#include "../U7/app.c"
TIM_HandleTypeDef source_timer;
unsigned source_step(unsigned pressed){
    keys_down=pressed;
    ++ticks100;
    source_poll();
    HAL_TIM_PeriodElapsedCallback(&source_timer);
    assert((od & GPIO_PIN_7) && (analog & GPIO_PIN_8));
    assert(!!(pa & 192) == !(pb & GPIO_PIN_7));
    return pa & 192;
}
#ifdef SOURCE_TEST
int main(void){
    source_boot();
    assert(source_step(0)==0);
    unsigned low=0;
    for(unsigned i=0;i<500;i++)
        low += source_step(i<240 ? KEY2_Pin : 0)==LOAD_A_Pin;
    assert(low==50);
    low=0;
    for(unsigned i=0;i<650;i++)
        low += source_step(i<250 ? KEY3_Pin : 0)==LOAD_B_Pin;
    assert(low==200);
    for(unsigned i=0;i<31500;i++)
        if(i<210) source_step(KEY4_Pin);
        else assert(source_step(KEY4_Pin)==LOAD_A_Pin);
    assert(source_step(0)==0);
    for(unsigned i=0;i<250;i++) source_step(0);
    for(unsigned i=0;i<300;i++) source_step(KEY4_Pin);
    for(unsigned i=0;i<250;i++) source_step(KEY1_Pin | KEY4_Pin);
    assert(source_step(KEY1_Pin)==0);
    for(unsigned i=0;i<250;i++) source_step(0);
    unsigned starts=0, width=0, prev=0;
    for(unsigned i=0;i<2050000;i++){
        unsigned v=source_step(i<250 ? KEY5_Pin : 0);
        if(v && !prev) ++starts;
        if(v) ++width;
        if(!v && prev){
            assert(width==(prev==LOAD_A_Pin ? 50u : 200u));
            width=0;
        }
        prev=v;
    }
    assert(starts==100 && !prev);
    puts("PASS U7: boot, K2/K3 50/200 ticks, HOLD, RESET, 100 matching SYNC intervals");
}
#endif
