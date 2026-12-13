"""PT1 codec, measurement and deterministic demo data. No GUI dependencies."""
from dataclasses import dataclass
import csv

@dataclass
class Trace:
    seq: int
    limit: int
    rows: list
    source: str
    def check(self):
        if not (len(self.rows)==1000 and 1<=self.seq and 100<=self.limit<=12000):
            raise ValueError('事件头或点数错误')
        n=len(self.rows[0])
        if n not in (1,2) or any(len(r)!=n or any(x<0 or x>16000 for x in r) for r in self.rows):
            raise ValueError('通道或数值错误')
        return self

    def metrics(self):
        self.check()
        low=0
        for r in self.rows[200:]:
            if r[0]>=self.limit:break
            low+=1
        return [min(c) for c in zip(*self.rows[200:])],low/10,low==800

    def write(self,path):
        self.check()
        with open(path,'w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f)
            w.writerow(['source','id','limit_mV','time_us','ch1_mV']+(['ch2_mV'] if len(self.rows[0])==2 else []))
            for i,r in enumerate(self.rows):
                w.writerow([self.source,self.seq,self.limit,(i-200)*100,*r])
    @classmethod
    def read(cls,path):
        with open(path,encoding='utf-8-sig') as f:
            header,*data=csv.reader(f)
        if len(data)!=1000 or len(header) not in (5,6):raise ValueError('需要 1000 个采样点')
        source,seq,limit=data[0][:3]
        for i,r in enumerate(data):
            if len(r)!=len(header) or r[:3]!=data[0][:3] or int(r[3])!=(i-200)*100:
                raise ValueError('事件不一致或时间轴缺点')
        return cls(int(seq),int(limit),[tuple(map(int,r[4:])) for r in data],source).check()

def demo(seq=1,width=50,channels=2):
    low=4173 if width!=200 else 3328
    rows=[]
    for i in range(1000):
        x=low if 200<=i<200+width else 4988
        rows.append((x+((i*17)%9)-4,4995+(i*3%7)-3)[:channels])
    return Trace(seq,4500,rows,'SYNTHETIC').check()

class Decoder:
    def __init__(self):
        self.header=None
        self.rows=[]
    def line(self,text):
        fields=text.strip().split(',')
        if fields[0]=='PT1':
            self.header=None
            seq,n,limit,rate,pre,count=map(int,fields[1:])
            if (rate,pre,count)!=(10000,200,1000) or n not in (1,2):raise ValueError('帧格式不支持')
            self.header=(seq,n,limit)
            self.rows=[]
        elif self.header:
            seq,n,limit=self.header
            if fields[0]=='END':
                self.header=None
                if len(fields)!=2 or int(fields[1])!=sum(map(sum,self.rows)):raise ValueError('数据校验和不符')
                return Trace(seq,limit,self.rows,'UART').check()
            if len(fields)!=n or len(self.rows)>=1000 or not all(x.isdigit() for x in fields):
                self.header=None
                raise ValueError('串口帧中断')
            self.rows.append(tuple(map(int,fields)))
        else:
            return text.strip()
