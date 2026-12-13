"""PowerTrace Studio. Run with Python 3.10+ and Tk. Only live serial needs pyserial."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import sys,queue,threading
from trace import Trace,Decoder,demo
sys.path.append(str(Path(__file__).resolve().parents[1]/'build/site'))
try:
    import serial
    from serial.tools.list_ports import comports
except ImportError:
    serial=None

BG='#0b1421'
PANEL='#132236'
FG='#ecf3fc'
MUTED='#99afc7'
MINT='#57e7bf'
BLUE='#74aaff'
ORANGE='#ffc678'

class Studio:
    def __init__(self,root):
        self.root=root
        root.title('PowerTrace Studio    /    低压事件记录')
        root.geometry('1080x720')
        root.minsize(880,610)
        root.configure(bg=BG)
        self.link=None
        self.records=[]
        self.q=queue.Queue()
        self.item=None
        self.count=0
        self.session=0
        self.buffer=''
        def strip(bg=BG):
            f=tk.Frame(root,bg=bg)
            f.pack(fill='x',padx=24,pady=(14,0))
            return f
        def label(parent,title,color=FG,size=11):
            x=tk.Label(parent,text=title,bg=parent['bg'],fg=color,font=('Microsoft YaHei UI',size,'bold'))
            x.pack(side='left',padx=(0,12))
            return x
        def button(f,t,cmd,accent=False):
            x=tk.Button(f,text=t,command=cmd,relief='flat',bd=0,padx=12,pady=6,cursor='hand2',
                bg=MINT if accent else PANEL,fg=BG if accent else FG,font=('Microsoft YaHei UI',10,'bold'))
            x.pack(side='left',padx=(0,7))
            return x
        f=strip()
        label(f,'PowerTrace',MINT,20)
        label(f,'STUDIO     /     10 kS/s',MUTED)
        self.source=label(f,'',ORANGE)
        self.received=label(f,'本次接收 0 帧',BLUE)
        f=strip()
        self.port=ttk.Combobox(f,width=10)
        self.port.pack(side='left',padx=(0,8))
        button(f,'刷新',self.refresh)
        self.connect=button(f,'连接',self.toggle,True)
        self.refresh()
        for title,c in [('最近一条','r'),('更早','<'),('门限 −','-'),('门限 +','+'),('读门限','?')]:
            button(f,title,lambda c=c:self.send(c))
        f=strip()
        for title,ms in [('模拟 5 ms',50),('模拟 20 ms',200),('模拟长跌落',800)]:
            button(f,title,lambda ms=ms:self.show(demo(1,ms)))
        button(f,'打开 CSV',self.load)
        button(f,'导出 CSV',self.save,True)
        self.history=ttk.Combobox(f,width=23,state='readonly')
        self.history.pack(side='left',padx=4)
        self.history.bind('<<ComboboxSelected>>',lambda _:self.show(self.records[self.history.current()],False))
        self.stats=label(strip(),' ',FG,14)
        self.graph=tk.Canvas(root,bg=PANEL,highlightthickness=0)
        self.graph.pack(fill='both',expand=True,padx=24,pady=16)
        self.graph.bind('<Configure>',self.draw)
        self.graph.bind('<Motion>',self.hover)
        self.status=tk.Label(root,bg=BG,fg=MUTED,font=('Microsoft YaHei UI',10),anchor='w')
        self.status.pack(fill='x',padx=24,pady=(0,16))
        root.protocol('WM_DELETE_WINDOW',self.close)
        self.show(demo())
        self.status['text']='离线演示使用合成数据。连接主机后，串口事件自动保存到 captures。'
        root.after(80,self.poll)

    def refresh(self):
        self.port['values']=[p.device for p in comports()] if serial else []
        if self.port['values']:self.port.current(0)
    def toggle(self):
        if self.link:
            self.session+=1
            self.link.close()
            self.link=None
            self.connect['text']='连接'
            self.status['text']='已断开'
            return
        if not serial:
            messagebox.showinfo('串口依赖','请安装 pyserial 3.5。离线回放不依赖串口库。')
            return
        try:self.link=serial.Serial(self.port.get(),115200,timeout=0.2)
        except Exception as e:
            self.status['text']=str(e)
            return
        self.session+=1
        self.count=0
        self.received['text']='本次接收 0 帧'
        self.connect['text']='断开'
        self.status['text']='等待事件。上方来源标注对应当前波形。'
        threading.Thread(target=self.reader,args=(self.link,self.session),daemon=True).start()
    def reader(self,link,session):
        dec=Decoder()
        buf=b''
        while link.is_open:
            try:
                s=link.read_until(b'\n',128)
                if not s:continue
                buf+=s
                if len(buf)>160:buf=b'';dec=Decoder();continue
                if not buf.endswith(b'\n'):continue
                line,buf=buf,b''
                event=dec.line(line.decode('ascii'))
                if event:self.q.put((session,event))
            except ValueError as e:
                dec=Decoder()
                self.q.put((session,'丢弃错误帧  '+str(e)))
            except Exception as e:
                self.q.put((session,e))
                break
    def poll(self):
        while not self.q.empty():
            session,e=self.q.get()
            if session!=self.session:continue
            if isinstance(e,Trace):
                self.show(e)
                self.count+=1
                self.received['text']=f'本次接收 {self.count} 帧'
                try:
                    from datetime import datetime
                    d=Path(__file__).resolve().parents[1]/'captures'
                    d.mkdir(exist_ok=True)
                    p=d/(datetime.now().strftime('%Y%m%d-%H%M%S-%f')+f'-{e.seq}.csv')
                    e.write(p)
                    self.status['text']='已保存  '+p.name
                except OSError as exc:self.status['text']=str(exc)
            else:
                if isinstance(e,Exception) and self.link:self.toggle()
                self.status['text']=str(e)
        self.root.after(80,self.poll)
    def send(self,c):
        if self.link:
            try:self.link.write(c.encode())
            except Exception as e:self.status['text']=str(e)
        else:self.status['text']='请先连接主机'
    def close(self):
        if self.link:self.link.close()
        self.root.destroy()
    def load(self):
        p=filedialog.askopenfilename(filetypes=[('PowerTrace CSV','*.csv')])
        if p:
            try:self.show(Trace.read(p))
            except Exception as e:messagebox.showerror('无法读取',str(e))
    def save(self):
        p=filedialog.asksaveasfilename(defaultextension='.csv',initialfile=f'{self.item.source}-{self.item.seq}.csv')
        if p:self.item.write(p)
    def show(self,t,remember=True):
        self.item=t
        if remember:
            self.records=[t,*self.records[:119]]
            self.history['values']=[f'{i+1}   {r.source}  #{r.seq}' for i,r in enumerate(self.records)]
            self.history.current(0)
        mins,width,clip=t.metrics()
        self.source['text']=('合成示例' if t.source=='SYNTHETIC' else '串口记录' if t.source=='UART' else '导入数据')+f'    #{t.seq}'
        self.stats['text']='       '.join([f'CH{i+1} 最低 {m/1000:.3f} V' for i,m in enumerate(mins)]+[f'跌落 {"≥" if clip else ""}{width:.1f} ms',f'门限 {t.limit/1000:.2f} V'])
        self.draw()
    def draw(self,event=None):
        c=self.graph
        c.delete('all')
        w,h=c.winfo_width(),c.winfo_height()
        if w<200 or h<100:return
        t=self.item
        top=max(6000,((max(max(map(max,t.rows)),t.limit)+1199)//1000)*1000)
        x=lambda i:60+(w-92)*i/1000
        y=lambda v:h-42-(h-76)*v/top
        for j in range(7):
            v=j*top/6
            c.create_line(60,y(v),w-32,y(v),fill='#263b53')
            c.create_text(32,y(v),text=f'{v/1000:.1f} V',fill=MUTED)
        for i in range(0,1001,100):
            c.create_line(x(i),34,x(i),h-42,fill=ORANGE if i==200 else '#263b53')
            c.create_text(x(i),h-21,text=f'{(i-200)//10} ms',fill=MUTED)
        c.create_line(60,y(t.limit),w-32,y(t.limit),dash=(6,4),fill=ORANGE)
        for k in reversed(range(len(t.rows[0]))):
            color=[MINT,BLUE][k]
            c.create_line(*[(x(i),y(r[k])) for i,r in enumerate(t.rows)],fill=color,width=2)
            c.create_text(85+k*170,17,text=['CH1  负载端','CH2  电源端'][k],fill=color)
        c.create_text(w-120,17,text='0 ms   触发点',fill=ORANGE)
    def hover(self,event):
        i=round((event.x-60)*1000/max(1,self.graph.winfo_width()-92))
        self.graph.delete('cursor')
        if 0<=i<1000:
            txt=f'{(i-200)/10:+.1f} ms    '+'    '.join(f'CH{k+1}   {v/1000:.3f} V' for k,v in enumerate(self.item.rows[i]))
            self.graph.create_line(event.x,32,event.x,self.graph.winfo_height()-42,fill=MUTED,tags='cursor')
            self.graph.create_text(self.graph.winfo_width()/2,17,text=txt,fill=FG,tags='cursor')

if __name__=='__main__':
    root=tk.Tk()
    Studio(root)
    root.mainloop()
