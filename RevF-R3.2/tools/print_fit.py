"""Optional A4 overlay generator. Requires reportlab 4.x and a Chinese TrueType font."""
import sys
from reportlab import rl_config
rl_config.useA85 = 0
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from mechanical import read, ROOT, NAME, EVIDENCE
import json

font = sys.argv[1] if len(sys.argv)>1 else 'C:/Windows/Fonts/msyh.ttc'
pdfmetrics.registerFont(TTFont('zh',font,subfontIndex=0))
c = canvas.Canvas(str(ROOT/'fit-A4.pdf'),pagesize=A4,invariant=True)
c.setTitle('PowerTrace R3.2 | 1:1 assembly check')
ink,teal,slate,orange = '#142E45','#006960','#456278','#994015'
def text(x,y,s,size=10,color=ink,face='zh'):
    c.setFillColor(HexColor(color))
    c.setFont(face,size)
    c.drawString(x*mm,(297-y)*mm,s)
def rule(x,y,X,Y,w=.18,color=slate):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(w*mm)
    c.line(x*mm,(297-y)*mm,X*mm,(297-Y)*mm)
def capsule(x,y,w,h,fill,stroke=ink,r=None):
    c.setStrokeColor(HexColor(stroke))
    c.setFillColor(HexColor(fill))
    c.setLineWidth(.09*mm)
    c.roundRect((x-w/2)*mm,(297-y-h/2)*mm,w*mm,h*mm,
                (min(w,h)/2 if r is None else r)*mm,stroke=1,fill=1)
edge,pth,npth,mask=read()
board=json.loads((EVIDENCE/'pcb-readback.json').read_bytes())['data']
text(18,18,'POWERTRACE    /    REV F R3.2                                       ASSEMBLY     01',10,teal,'Helvetica-Bold')
text(18,32,'首板装配核对纸样',22)
text(18,42,'A4 竖向打印，选择“实际大小 / 100%”，取消适合纸张。先量下方横线，确认长 100 mm。',10)
rule(18,53,118,53,.24,teal)
for i in range(11):
    x=18+10*i
    rule(x,53,x,49 if i%5==0 else 51,.24,teal)
text(121,54,'100 mm',9,teal,'Helvetica-Bold')
text(18,67,'01   元件面   1 : 1',11,teal)
text(108,67,'02   从背面看   1 : 1',11,teal)
for left,reverse in [(24,False),(116,True)]:
    def pt(x,y):
        return left+(50-x if reverse else x),76+49-y
    capsule(left+25,76+(49-edge)/2,50,49-edge,'#ffffff',ink,1.778)
    if not reverse:
        for ref in ['SW1','J1']:
            if ref=='SW1':
                capsule(*pt(44.5516,17.272),8.6,6.8,'#e5f3f1',teal,.1)
            else:
                for n,net,x,y,pad,ang,z,hole in board[ref]['pads']:
                    if z==1:
                        capsule(*pt(x*.0254,y*.0254),pad[1]*.0254,pad[2]*.0254,'#cde1e3',teal,0)
            if ref=='SW1':
                for n,net,x,y,pad,ang,z,hole in board[ref]['pads']:
                    if n in ('7','8'):
                        capsule(*pt(x*.0254,y*.0254),pad[1]*.0254,pad[2]*.0254,'#cde1e3',teal)
        text(left+33,109,'SW1',6,teal,'Helvetica-Bold')
        text(left+14,124,'J1',6,teal,'Helvetica-Bold')
    else:
        for x,y,w,h,round_ in mask:
            if any(dist2<.01 for dist2 in ((x-X)**2+(y-Y)**2 for X,Y,*_ in pth+npth)):
                continue
            capsule(*pt(x,y),w,h,'#ffd39b' if abs(w-1.9304)<.001 else '#cfe6ea',teal)
        text(left+43.3,97.9,'TP8',6,orange,'Helvetica-Bold')
        text(left+22,100.2,'TP9',6,teal,'Helvetica-Bold')
    for x,y,w,h in pth+npth:
        capsule(*pt(x,y),w,h,'#ffffff')
    text(left,133,'50.000 x 49.622 mm',8,slate,'Helvetica')
rule(18,140,192,140,.22)
text(18,151,'03   三处试装记录',13,teal)
for y,label,detail in [
(165,'J1    USB-C','定位柱插入两孔，确认四脚同时入槽。核对前沿伸出、线缆插到底及外壳避让。'),
(187,'SW1    双刀双掷','卡脚间距 8.20 mm，槽 1.00 × 2.00 mm。试保持力和行程，断电量两档导通。'),
(209,'TP8    F33','背面两排下载口之间的大圆盘。断电固定绝缘表夹，确认不碰排针焊点再上电。')]:
    text(18,y,label,10,ink)
    text(54,y,detail,9,ink)
    text(18,y+10,'结果 / 备注',8,slate)
    rule(38,y+10,192,y+10,.14)
text(18,236,'纸样用途与限制',11,orange)
text(18,245,'实线为板边中心线，孔槽取自制造钻孔文件。图中仅标关键接点，未画走线或全部元件外形。',9)
text(18,253,'纸样只用于位置比对。槽公差、卡扣、触点方向、插合和焊后表夹净空仍需实物验证。',9)
text(18,261,'不要用本页代替 Gerber 文件。板厂工艺审查另见 DFM 记录，投板须单独确认。',9,orange)
rule(18,274,192,274)
text(18,282,NAME+'    /    A4    /    100%',8,slate,'Helvetica-Bold')
text(143,282,'#嘉立创EDA AI生态热身赛',8,slate)
c.save()
