"""Read-only R3.2 Gerber / drill / native pad review. Distances in mm."""
import csv
import io
import json
import math
from collections import Counter
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from check_fit import flashes
from controls import DIGEST, SOURCE, VIA
sys.path.insert(0, str(HERE.parents[1]/'tools'))
import mechanical

for entry in (HERE/'SHA256SUMS').read_text('utf8').splitlines():
    h, filename = entry.split('  ',1)
    if sha256((HERE/filename).read_bytes()).hexdigest()!=h:
        raise ValueError(filename)

if not __debug__:
    raise SystemExit('Enable assertions')
assert sha256(SOURCE.read_bytes()).hexdigest()==DIGEST and SOURCE==mechanical.GERBER
evidence=mechanical.EVIDENCE
for row in (HERE.parents[1]/'SHA256SUMS').read_text('utf8').splitlines():
    digest, path = row.split('  ',1)
    assert sha256((HERE.parents[1]/path).read_bytes()).hexdigest()==digest, path

_, pth, npth, _ = mechanical.read()
with ZipFile(SOURCE) as z:
    vias = list(mechanical.holes(z.read(VIA).decode()))
    copper = {side:list(flashes(z.read(next(n for n in z.namelist() if n.endswith(ext))).decode()))
              for side,ext in [('T','.GTL'),('B','.GBL')]}
assert len(set(vias))==len(vias)==92 and set(vias)<=set(pth)
assert len(set(pth))==len(pth)==120 and len(npth)==4
board=json.loads((evidence/'pcb-readback.json').read_bytes())['data']
labels=[]
for ref,u in board.items():
    for pin,net,x,y,_,_,layer,_ in u['pads']:
        labels.append((ref+'.'+pin,net,layer,x*.0254,y*.0254))
for tag,net,x,y,_,hole in json.loads((evidence/'free.json').read_bytes()):
    layer=12 if hole else 2 if tag in ('TP4','TP7','TP8','TP9') else 1
    labels.append((tag,net,layer,x*.0254,y*.0254))
net_by_via={(round(x*.0254,6),round(y*.0254,6)):net
            for net,x,y,*_ in json.loads((evidence/'real.json').read_bytes())['vias']}


def flash(side, xy):
    (center,spec),=[(p,a) for p,a in copper[side] if math.dist(p,xy)<.003]
    typ,dims=spec.split(',')
    assert typ in ('C','O','R')
    values=list(map(float,dims.split('X')))
    return center, typ, values[0], values[-1]


def edge(a,b):
    def extent(obj):
        center, typ, w,h=obj
        r=0 if typ=='R' else min(w,h)/2
        return center,(w/2-r,h/2-r),r
    p,u,r=extent(a)
    q,v,s=extent(b)
    return math.hypot(*(max(abs(x-y)-i-j,0) for x,y,i,j in zip(p,q,u,v)))-r-s


def kind(a):
    _,typ,w,h=a
    if typ=='C':return 'r'+str(round(w/.0254,4))
    if typ=='R' and w==h:return 's'+str(round(w/.0254,4))
    return ('oval' if typ=='O' else 'rect')+str(round(w/.0254,4))+'x'+str(round(h/.0254,4))


def pairs(side):
    group1,group2=[],[]
    for tag,net,layer,x,y in labels:
        if tag in ('H1','H2') or layer not in (12,1 if side=='T' else 2):continue
        a=flash(side,(x,y))
        if layer==12:
            hole,=[p for p in pth if math.dist(p[:2],a[0])<.001]
            if hole[2]==hole[3]:
                group1.append((tag,a))
                continue
        group2.append((tag,a))
    return sorted((edge(a,b),pa,pb,kind(a),kind(b)) for pa,a in group1 for pb,b in group2)

# Coordinates come from plated/non-plated DRL, not rounded pad reports.
def hole_rows():
    rows=[]
    for x,y,w,h in pth+npth:
        matches=[t for t in labels if t[2]==12 and math.dist(t[3:],(x,y))<.003]
        if (x,y,w,h) in vias:
            assert not matches
            tag,net,cls='via',net_by_via[(round(x,6),round(y,6))],'via'
        elif not matches:
            assert (x,y,w,h) in npth and w==.6
            tag,net,cls='J1-post','','NPTH'
        else:
            (tag,net,*_),=matches
            cls='NPTH' if (x,y,w,h) in npth else 'PTH'
        rings=[]
        for side in 'TB':
            if tag=='J1-post':
                assert not any(math.dist(p,(x,y))<.003 for p,_ in copper[side])
                rings.extend(['no flash','',''])
                continue
            ctr,typ,a,b=flash(side,(x,y))
            offset=math.dist(ctr,(x,y))
            assert offset<.00025
            ring=min(a-w,b-h)/2
            if cls=='NPTH':
                assert tag in ('H1','H2') and ring==0 and not net
            elif cls=='via':
                assert abs(ring-.1778)<.00001 and a-w>=.15 and w>=.2
            else:
                assert ring-offset>=.25
                if w!=h:
                    assert typ=='O' and w>=.5 and h>=2*w-.00001
            rings.extend([f'{ring:.5f}',f'{offset:.7f}',f'{ring-offset:.7f}'])
        rows.append([cls,tag,net,x,y,round(w,6),round(h,6),*rings])
    assert Counter(r[0] for r in rows)=={'via':92,'PTH':28,'NPTH':4}
    for cls,criterion in [('via',.2),('PTH',.45)]:
        holes=[((x,y),'O',w,h) for key,_,_,x,y,w,h,*_ in rows if key==cls]
        gap=min(edge(a,b) for a,b in combinations(holes,2))
        assert gap>=criterion
        print(cls,'minimum hole-to-hole gap (mm)',round(gap,5))
    return rows


def match():
    data = list(csv.DictReader((HERE/'client.csv').read_text('utf8').splitlines()))
    assert len(data)==23
    nets={s:n for s,n,*_ in labels}
    result=[]
    for side in 'TB':
        candidates=pairs(side)
        danger=[p for p in candidates if p[0]<2.03]
        warning=sum(2.03<=p[0]<3.05 for p in candidates)
        print(side,'danger / warning',len(danger),warning)
        assert (len(danger),warning)==({'T':(15,24),'B':(8,6)}[side])
        def key(mm,a,b):
            return (f'{float(mm):.2f}',a,b)
        def normalize(obj):
            # DFM prints six significant digits in mil.
            import re
            return re.sub(r'[0-9.]+',lambda m:format(float(m[0]),'.6g'),obj)
        observed={}
        for row in data:
            if row['side']==side:
                k=key(row['mm'],row['object1'],row['object2'])
                observed.setdefault(k,[]).append(row['index'])
        assert Counter(key(d,normalize(x),normalize(y)) for d,a,b,x,y in danger)==Counter({k:len(v) for k,v in observed.items()})
        for d,a,b,x,y in danger:
            ids=observed[key(d,normalize(x),normalize(y))]
            category='switch' if b.startswith('SW1.') else 'probe' if b=='TP8' else 'different parts'
            result.append([side,'/'.join(ids),a,nets[a],b,nets[b],f'{d:.5f}',category])
    assert len(set((a,b)for _,_,a,_,b,*_ in result))==19
    return result


def compare(name,header,rows):
    s=io.StringIO()
    writer=csv.writer(s,lineterminator='\n')
    writer.writerow(header.split())
    writer.writerows(rows)
    path=HERE/name
    expected=s.getvalue().encode()
    assert path.read_bytes()==expected, name
    print(name,len(rows),'records verified')


compare('holes.csv','class label net x_mm y_mm width_mm length_mm top_nominal_mm top_offset_mm top_bound_mm bottom_nominal_mm bottom_offset_mm bottom_bound_mm',hole_rows())
compare('pairs.csv','side possible_rows A net_A B net_B edge_mm category',match())
