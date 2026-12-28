#include "../app.c"
int main(void){
    const char *expected[]={"","U5,ID_RX,TIMEOUT\n","U5,ID_MISMATCH,EF7016\n",
        "U5,HEADER_RX,EF4016,17,ERROR\n"};
    App_Init();
    for(scenario=1;scenario<=3;scenario++){
        reads=0; reply[0]=0;
        App_Run();
        assert(!selected && strcmp(reply,expected[scenario])==0);
        assert(reads==(scenario==3?19:0));
        printf("PASS %s",reply);
    }
}
