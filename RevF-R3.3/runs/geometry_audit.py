from pathlib import Path
import json, math,collections

from shapely import Point,LineString,box,STRtree
def main():
 b='P'
 d=Path(__file__).resolve().parents[1]/'verification'/'PowerTrace-F-R3.3'
 c=json.loads((d/'real.json').read_text())
 data=json.loads((d/'pcb-readback.json').read_text(encoding='utf8'))['data']
 for num,n,x,y,sh,hole in json.loads((d/'free.json').read_text()):
  data[num]={'pads':[[num,n,x,y,sh,0,12 if hole else (2 if num in ('TP4','TP7','TP8','TP9') else 1),hole]]}
 items=[];errors=[];ang=collections.Counter();rings=[];connections=collections.defaultdict(set)
 def add(n,z,t,g,label):items.append((n,z,t,g,str(label)))
 for r,o in data.items():
  for num,n,x,y,sh,rot,z,hole in o['pads']:
   w,h=sh[1:3] if sh[0]!='POLYGON' else (23.63,51.2)
   if rot%180:w,h=h,w
   if sh[0] in ['OVAL','ELLIPSE']:
    r0=min(w,h)/2
    g=LineString([(x-w/2+r0,y-h/2+r0),(x+w/2-r0,y+h/2-r0)]).buffer(r0)
   else:g=box(x-w/2,y-h/2,x+w/2,y+h/2)
   add(n,z,'p',g,r+'.'+num)
 if b=='P':
  for x in (320-2.89/.0254,320+2.89/.0254):add('HOLE',12,'h',Point(x,203.465).buffer(11.811),'J1')
  for x,y in [(1380,141),(1830,1450)]:add('HOLE',12,'h',Point(x,y).buffer(53.15),'mount')
 vias=c['vias']
 for n,x,y,h,o in vias:
  assert h==12 and o==26
  add(n,12,'v',Point(x,y).buffer(o/2),f'via{x},{y}')
 lines=c.get('lines',c.get('tracks'))
 for n,z,x,y,u,v,w in lines:
  g=LineString([(x,y),(u,v)])
  if not (x==u or y==v or abs(x-u)==abs(y-v)) or g.length<1:errors.append('slope '+str(g))
  add(n,z,'t',g.buffer(w/2),f'L{z} {x},{y}-{u},{v}')
 tree=STRtree([i[3] for i in items])
 low=1000;minpad=1000;minhole=1000
 for i,(n,z,t,g,l) in enumerate(items):
  added={'J1','SW1','C5','C15','C16','D1','D4','D5','D6','R12','R19','R20','TP8','TP9'}
  for j in tree.query(g,predicate='dwithin',distance=120):
   if j>=i:continue
   a,k,q,u,h=items[j]
   if k!=z and k!=12 and z!=12:continue
   dist=g.distance(u)
   if t=='v' and q=='p':minpad=min(minpad,dist)
   if t==q=='p':
    if not {l.split('.')[0],h.split('.')[0]}&added or l.split('.')[0]==h.split('.')[0]:continue
   elif n==a and not (t=='v' and q in ('p','v')):continue
   if q=='h':minhole=min(minhole,dist)
   elif n!=a:low=min(low,dist)
   if dist<(11.98 if q=='h' else 6.0)-.001:errors.append(f'{n} {l} vs {a} {h} {dist:.2f}')
 for i,(n,z,x,y,u,v,w) in enumerate(lines):
  l=LineString([(x,y),(u,v)])
  for p in l.coords:connections[n,z,p].update(k for k in l.coords if k!=p)
  for a,k,X,Y,U,V,W in lines[:i]:
   if n!=a or z!=k:continue
   s=LineString([(X,Y),(U,V)]);hit=l.intersection(s)
   if hit.is_empty:continue
   if hit.length:errors.append('overlap '+str(hit));continue
   p=hit.coords[0]
   connections[n,z,p].update(v for v in [*l.coords,*s.coords] if v!=p)
 for (n,z,(x,y)),others in connections.items():
  if len(others)==1:
   if not any(n==a and (k==z or k==12) and q in ('p','v') and u.covers(Point(x,y)) for a,k,q,u,h in items):
    errors.append(f'stub {n} {z} {x},{y}')
  for u,v in others:
   for X,Y in others:
    if (X,Y)<(u,v):
     dot=(X-x)*(u-x)+(Y-y)*(v-y)
     if dot>0:errors.append(f'acute {n} {z} {x},{y} {(u,v)} {(X,Y)}')
     if not dot:ang[('T' if len(others)>2 else 'L')+f' {n} {x},{y}']+=1
 widths={n:sorted({w for a,*xy,w in lines if a==n})for n in sorted(set(i[0] for i in lines))}
 report=dict(board=b,source='epcb2',segments=len(lines),vias=len(vias),viaDimensionsMil=[12,26],ringMil=7,nearestRingToPad=round(minpad,3),nearestForeignCopper=round(low,3),npth=round(minhole,3) if b=='P' else None,rightAngles=ang,widths=widths,errors=errors)
 print([s for s in ang if s[0]=='L']);print(b,len(lines),len(vias),minpad,low,*errors,sep='\n')
 print(json.dumps(report,indent=2))
 if errors:raise SystemExit(1)

if __name__ == '__main__':
 main()
