// One state advance per completed DMA scan. CH1 triggers after a stable high.
// Return 1 on the first low point and 2 once the capture window is complete.
typedef struct { unsigned valid,armed,post,high; } Detector;
static int advance(Detector *s,unsigned x,unsigned limit){
    if(s->valid<201)s->valid++;
    if(!s->post){
        if(x>=limit+60){
            if(s->high<10)s->high++;
            if(s->high>=10&&s->valid>=200)s->armed=1;
        }else s->high=0;
        if(s->armed&&x<limit){s->post=1;return 1;}
    }else if(s->post<3&&x>=limit){s->armed=0;s->post=0;}
    else if(++s->post==800)return 2;
    return 0;
}
