"""Optional mask check specific to the R3 Gerber export, using Shapely 2.x. Distances in mil except where marked mm."""
import zipfile
from shapely import Point,LineString,box,STRtree,Polygon
from math import *
from pathlib import Path as P
import os,json,re
os.chdir(P(__file__).resolve().parents[1])
z=zipfile.ZipFile('fabrication/PowerTrace-F-R3.1/Gerber.zip')
def shapes(ext):
 lines=z.read(next(x for x in z.namelist() if x.endswith(ext))).decode().splitlines()
 widths={};X=Y=0;region=False
 for lin in lines:
  if lin.startswith('%ADD'):
   m=re.match(r'%ADD(\d+)(\w+),([^*]*)',lin)
   widths[int(m[1])]=(m[2],[float(a)/.0254 for a in m[3].split('X')])
  if lin.startswith('G54'):ty,wh=widths[int(lin[4:-1])]
  if lin.startswith('G36'):region=True;points=[]
  if lin.startswith('G37'):
   if len(points)>2:yield Polygon(points).buffer(0)
   region=False
  m=re.match(r'G0([123])X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([123])',lin)
  if not m:continue
  x,y=int(m[2])/2540,int(m[3])/2540
  if m[6]=='3':
   if ty=='C':g=Point(x,y).buffer(wh[0]/2,48)
   elif ty=='O':
    w,h=wh;r=min(w,h)/2
    g=LineString([(x-w/2+r,y-h/2+r),(x+w/2-r,y+h/2-r)]).buffer(r,48)
   elif ty=='RoundRect':
    dia,u,v,q,a=wh;w=max(abs(u),abs(q));h=max(abs(v),abs(a));g=box(x-w,y-h,x+w,y+h).buffer(dia/2,48)
   else:raise Exception(ty)
   yield g
  if m[6]=='1':
   path=[(X,Y),(x,y)]
   if m[4]:
    i,j=int(m[4])/2540,int(m[5])/2540
    cx,cy=X+i,Y+j
    start=atan2(-j,-i);end=atan2(y-cy,x-cx);R=hypot(i,j)
    angle=(end-start)%(2*pi) if m[1]=='3' else -((start-end)%(2*pi))
    path=[(cx+R*cos(start+angle*q/72),cy+R*sin(start+angle*q/72)) for q in range(73)]
   if region:points.extend(path[1:])
   else:
    assert ty=='C'
    yield LineString(path).buffer(wh[0]/2,24)
  elif region:points.append((x,y))
  X,Y=x,y
board=json.loads(P('verification/PowerTrace-F-R3.1/pcb-readback.json').read_text('utf8'))['data']
vias=json.loads(P('verification/PowerTrace-F-R3.1/real.json').read_text('utf8'))['vias']
for side in ('T','B'):
 silk=list(shapes('G'+side+'O'));mask=list(shapes('G'+side+'S'));st=STRtree(silk);mt=STRtree(mask)
 def gap(g):return g.distance(silk[st.nearest(g)])
 if not silk or not mask: raise ValueError('Missing layer')
 print(side,len(silk),len(mask),'intersections',sum(gap(g)<=0 for g in mask))
 # Read the Gerber shapes, without assuming that the library expansion was exported.
 pairs=[g.distance(other) for i,g in enumerate(mask) for other in mask[i+1:]]
 print('minimum opening gap mm',side,round(min(pairs)*.0254,5))
 if min(pairs)*.0254 < .10 or any(gap(g)<=0 for g in mask):
  raise ValueError('Check mask gaps and silkscreen overlaps')
 if side=='T':
  pins=sorted((pad for pad in board['J1']['pads'] if pad[6]==1),key=lambda a:a[2])
  windows=[mask[mt.nearest(Point(p[2],p[3]))] for p in pins]
  if len(windows)!=12:raise ValueError('J1 contact count')
  bridges=[a.distance(b)*.0254 for a,b in zip(windows,windows[1:])]
  print('J1 opening gaps mm from left', [round(x,5) for x in bridges])
  print('J1 minimum opening gap mm',round(min(bridges),5))
  if min(bridges)<.14:raise ValueError('J1 mask margin regression')
 print('via to silk nearest center',sorted((round(gap(Point(x,y)),2),x,y) for _,x,y,*_ in vias)[:10])
 print('smallest pad-silk',sorted((round(gap(g),2),round(g.centroid.x),round(g.centroid.y)) for g in mask)[:12])
 checks=[(a,k[0],k[2],k[3]) for a in ['J1','SW1','C15','C16','D1','D4','D5','D6','R12','R19','R20','U4'] for k in board[a]['pads'] if a!='U4' or k[0] in ['47','48','1']] if side=='T' else [(name,'',x,y) for name,net,x,y,*rest in json.loads(P('verification/PowerTrace-F-R3.1/free.json').read_text('utf8')) if name in ('TP8','TP9')]
 for a,i,x,y in checks:
  m=mask[mt.nearest(Point(x,y))]
  if not m.covers(Point(x,y)):raise ValueError(('Unmatched mask',a,i))
  if a=='U4' and i in ('1','48') and gap(m)<6:raise ValueError('U4 silkscreen margin regression')
  print(a,i,round(gap(m),3),[round(z,2) for z in m.bounds])

 print('via edge to mask windows',side,sorted((round(Point(x,y).distance(mask[mt.nearest(Point(x,y))])-13,2),x,y) for _,x,y,*_ in vias)[:4])
 print('via rings intersecting mask',sum(1 for n,x,y,*_ in vias if Point(x,y).distance(mask[mt.nearest(Point(x,y))])<=13))
 print('drill edge to silk minimum',min(gap(Point(x,y))-6 for _,x,y,*_ in vias))
print('bottom paste',z.read(next(n for n in z.namelist() if n.endswith('GBP'))).decode().splitlines()[-9:])
for p in ['fabrication/PowerTrace-F-R3.1/Gerber.zip']:
 if not P(p).is_file():continue
 z=zipfile.ZipFile(p)
 mask=list(shapes('GTS'));mt=STRtree(mask);silk=list(shapes('GTO'));st=STRtree(silk)
 m=mask[mt.nearest(Point(1008.27,503.19))]
 print(p,'U4.48 closest silk',gap(m),'nearest adjacent opening',sorted(m.distance(g) for g in mask)[1])
