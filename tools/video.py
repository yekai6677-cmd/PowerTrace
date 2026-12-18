"""Render the project walkthrough from CLI artifacts and the labelled synthetic CSV."""
import os,sys,json,csv,subprocess
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[1])
sys.path.append('build/site')
import imageio_ffmpeg
ff=imageio_ffmpeg.get_ffmpeg_exe()
Path('build').mkdir(exist_ok=True)
rep=json.loads(Path('docs/replay.json').read_text(encoding='utf8'))
csvdata=list(csv.DictReader(open('examples/synthetic-5ms.csv',encoding='utf-8-sig')))
assert all(p['source']=='SYNTHETIC' for p in csvdata)
duration=7
preamble="""[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Body,Microsoft YaHei,26,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
mint='6FE6BC'
white='F0F6FF'
blue='82B1FF'
gray='9EB6D2'
def stamp(s):
    return '0:00:%05.2f'%s
def text(x,y,t,size=24,color=white,delay=0,bold=0,extra=''):
    global script
    mark='{\\an7\\pos(%d,%d)\\fs%d\\b%d\\c&H%s&\\fad(160,0)%s}'%(x,y,size,bold,color[4:6]+color[2:4]+color[:2],extra)
    script+='Dialogue: 0,'+stamp(delay)+','+stamp(duration)+',Body,,0,0,0,,'+mark+t+'\n'
def stroke(x1,y1,x2,y2,c):
    text(0,0,f'm {x1} {y1} l {x2} {y2} {x2} {y2+2} {x1} {y1+2}',1,c,extra='\\p1')
def begin(n,title,sub):
    global script
    script=preamble
    text(55,32,'POWERTRACE    /    STM32',22,mint,0,1)
    text(1085,32,'%02d    /    06'%n,22,gray)
    text(54,85,title,44,white,.12,1)
    text(56,154,sub,23,gray,.22)
    stroke(55,636,1224,636,'264259')
    stroke(55,636,55+195*n,636,mint)
    text(55,661,'嘉立创 EDA CLI   ·   设计回放     /     硬件待实测',19,gray)
    text(941,661,'yekai6677-cmd / PowerTrace',19,gray)
def render(idx,board=None):
    s='build/scene%d.ass'%idx
    Path(s).write_text(script,encoding='utf-8-sig')
    cmd=[ff,'-v','error','-y','-f','lavfi','-i','color=c=0x091625:s=1280x720:r=15:d=7']
    if board:
        cmd+=['-i','docs/'+board+'-pcb.png']
        graph='[1:v]crop=1320:945:420:205,scale=570:408[b];[0:v][b]overlay=650:207,'
    else:graph='[0:v]'
    graph+='ass='+s+'[v]'
    cmd+=['-filter_complex',graph,'-map','[v]','-an','-c:v','libx264','-crf','17','-preset','veryfast','-pix_fmt','yuv420p','-t','7','build/scene%d.mp4'%idx]
    subprocess.run(cmd,check=True)
def line(i,t,col=white):
    text(58,238+63*i,t,25,col,.5+.38*i)
begin(1,'舵机一动，开发板就复位','目标是在万用表读数恢复正常后，还能回看掉电前后的 100 毫秒。')
line(0,'输入愿望',mint)
line(1,'“记录 5 V 供电跌落，保存事发前后的电压。”')
line(2,'python agent/wish.py base --eda',blue)
line(3,'共地直流 0–12 V      /      CH1 门限 4.50 V')
line(4,'STM32G030C8T6      /      采样目标 10 kS/s')
line(5,'20 ms 事前数据    +    80 ms 事后数据',mint)
render(1)
for idx,key,name,title,sub in [(2,'base','PowerTrace','从愿望到第一块记录板','单通道主机   /   56 × 40 mm   /   右上预留第二路输入位置'),(3,'upgrade','PowerTrace-B','追加愿望，保留旧板布局','在原工程副本增加第二路，用同一事件对比负载端和电源端。'),(4,'source','FaultBox','只用手持万用表，怎样演示','故障源独立供电。只接 OUT 到 IN1，GND 到 GND。禁止接负载。')]:
    begin(idx,title,sub)
    r=rep[key]
    line(0,r['command'],blue)
    if idx==2:
        line(1,'原理图 → 布局布线 → 敷铜 → 检查')
        line(2,'输出可编辑工程、BOM 和 CPL')
        line(3,'Gerber 含双面铜层、阻焊与钻孔')
    if idx==3:
        line(1,'PA1 → AN2     /     增加 5 个器件')
        line(2,'29 个原器件、226 段走线均保留')
        line(3,'板框与 34 个原过孔保持不变')
    if idx==4:
        line(1,'K1 正常    /    K4 长按测稳态电压')
        line(2,'K2 目标 5 ms    /    K3 目标 20 ms')
        line(3,'K5 连发 100 次，现场记录捕获数')
    line(4,f"{r['components']} 个器件    /    {r['pads']} 个焊盘")
    line(5,f"DRC   {r['drc']}     /     未连接   {r['ratlines']}",mint)
    render(idx,name)
begin(5,'回放一条 5 ms 的合成记录','examples/synthetic-5ms.csv    /    下面是算法示例，不能用于宣称实机精度。')
text(58,220,'CH1    负载端',22,mint)
text(300,220,'CH2    电源端',22,blue)
for v in [4000,4500,5000]:
    y=560-int((v-4000)*.25)
    stroke(150,y,1200,y,'945B36' if v==4500 else '254357')
    text(58,y-15,'%.1f V'%(v/1000),20,gray)
for k,c in [('ch2_mV',blue),('ch1_mV',mint)]:
    points=[]
    for row in csvdata[100:400]:
        x=150+int((int(row['time_us'])+10000)*.035)
        y=560-int((int(row[k])-4000)*.25)
        points.append((x,y))
    poly='m '+' '.join(map(str,points[0]))+' l '+' '.join('%d %d'%p for p in points[1:]+[(x,y+4) for x,y in points[::-1]])
    text(0,0,poly,1,c,.5,extra='\\p1\\clip(0,0,150,720)\\t(0,3000,\\clip(0,0,1230,720))')
for x,at in [(500,1.5),(675,2.0)]:
    text(0,0,f'm {x} 313 l {x+3} 313 {x+3} 520 {x} 520',1,mint,at,extra='\\\\p1')
for t in range(-10,21,5):text(132+(t+10)*35,580,str(t)+' ms',18,gray)
text(738,476,'CH1 最低 4.169 V    /    5.0 ms',25,mint,3.5)
render(5)
begin(6,'如果第二次愿望与锁定要求冲突','先运行约束检查。退出码 2 表示没有向编辑器写入改动。')
line(0,'python agent/wish.py conflict --eda',blue)
line(1,'“增加第二路，同时移动 USB-C 接口。”')
line(2,'拒绝执行    /    '+rep['conflict']['result']['reasons'][0],'FBC97B')
line(3,'python tests/acceptance.py',blue)
line(4,'复查板框、铜线、制造包哈希与 CSV 读写')
line(5,'留待实板验证    /    检出率、脉宽、精度、温升',mint)
render(6)
Path('build/join.txt').write_text(''.join(f"file scene{i}.mp4\n" for i in range(1,7)))
subprocess.run([ff,'-v','error','-y','-f','concat','-safe','0','-i','build/join.txt','-c','copy','-metadata','description=#嘉立创EDA AI生态热身赛','-movflags','+faststart','docs/walkthrough.mp4'],check=True)
