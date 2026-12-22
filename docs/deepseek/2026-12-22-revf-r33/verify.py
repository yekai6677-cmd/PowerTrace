"""Verify public evidence and optionally the complete original return. No returned code is run."""
from pathlib import Path
from zipfile import ZipFile
import json, hashlib, sys, math, re

if not __debug__:
    raise SystemExit('Run without -O')
here = Path(__file__).resolve().parent
root = here.parents[2]
rev = root/'RevF-R3.3'
def sha(b):
    return hashlib.sha256(b).hexdigest()

def verify(data, manifest):
    rows = [line.split('  ', 1) for line in manifest.decode('utf-8-sig').splitlines()]
    assert len(rows) == len(data) == len(set(k for h,k in rows))
    for h,k in rows:
        assert sha(data[k]) == h, k

manifest = (here/'source-SHA256SUMS').read_bytes()
assert sha(manifest) == '5551b28635640383bb4b3ffa8ed9ba9155f35052e35f19add7f3f7f8b71df707'
if len(sys.argv)>1:
    path = Path(sys.argv[1])
    assert sha(path.read_bytes()) == '33f7ebe63b3bb2cffb0017e9248887ec82e3c99d7575e882c48ab1f34167a055'
    with ZipFile(path) as z:
        data = {k.split('/',1)[1]:z.read(k) for k in z.namelist()}
        assert len(data)==len(z.namelist())==136 and data.pop('SHA256SUMS')==manifest
        verify(data,manifest)
        print('135 return entries OK')
with ZipFile(here/'public.zip') as z:
    data = {k:z.read(k) for k in z.namelist()}
    assert len(data)==len(z.namelist())==53
    verify(data,b'\n'.join(l for l in manifest.splitlines() if l.split(b'  ',1)[1].decode() in data))
    assert data['report/REPORT.md']==(here/'REPORT.md').read_bytes()
packet = root/'docs/PowerTrace-RevF-R3.3-DeepSeek.zip'
assert sha(packet.read_bytes())=='e58c4eaa3d353ba65051f6b85d02e273c54793c745c7fae8e073bebc50d2b215'
with ZipFile(packet) as z:
    entries = {k:z.read(k) for k in z.namelist()}
    table = entries.pop('SHA256SUMS')
    verify(entries,table)
    assert len(entries)==122
    for k in ('RevF-R3.3/fabrication/PowerTrace-F-R3.3/Gerber.zip','RevF-R3.3/preflight/DFM.pdf'):
        assert entries[k]==(root/k).read_bytes()
logs = {k:v for k,v in data.items() if k.startswith('evidence/step') and k.endswith('.meta.json')}
assert len(logs)==12 and all(json.loads(v)['exit_code']==0 for v in logs.values())
for step in ('01_root','11_final'):
    assert sha(table).encode() in data['evidence/step'+step+'_check_inputs.stdout.bin']
for n in ('01','02'):
    base = 'evidence/native-'+n+'/'
    r = json.loads(data[base+'run.json'])
    assert r['passed'] and r['closed'] and r['copyUnchanged']
    assert r['manifest']==sha(entries['RevF-R3.3/SHA256SUMS'])
    assert r['before']==r['after'] and len(r['before'])==6
    for k,v in r['before'].items():
        assert sha(entries['RevF-R3.3/hardware/PowerTrace-F-R3.3/'+k])==v
    a = json.loads(data[base+'native-raw.json'])['value']
    assert a['pinMap']==json.loads((rev/'runs/native-raw.json').read_bytes())['value']['pinMap']
    assert a['schematicCount']==a['pcbCount']==61 and a['netCount']==42
    assert a['diff']==[] and a['drc']['totalCount']==a['ratlines']['total']==0
    assert len(a['checks'])==2 and all(c['consistent'] and not c['diagnostics'] and
        not c['scan']['overlaps'] and not c['scan']['uncheckedComponents'] for c in a['checks'])
print('Public evidence, input, 11 steps + retry, both native checks OK')

# R3.3 only. Verify the actual D10 semicircles in addition to the polygon in rings.py.
with ZipFile(rev/'fabrication/PowerTrace-F-R3.3/Gerber.zip') as z:
    sys.path.insert(0,str(rev/'tools'))
    from mechanical import holes
    mounts = [p for p in holes(z.read('Drill_NPTH_Through.DRL').decode()) if p[2]>2]
    assert len(mounts)==2
    for layer in ('TopLayer.GTL','BottomLayer.GBL'):
        text = z.read('Gerber_'+layer).decode()
        assert '%FSLAX45Y45*%' in text and '%MOMM*%' in text and '%LPC' not in text
        width = float(re.search(r'%ADD10C,([.0-9]+)\*%',text)[1])
        for x,y,d,_ in mounts:
            X,Y = round(x*1e5), round(y*1e5)
            radius = 185414
            pos = text.index(f'G01X{X-radius}Y{Y}D02*\nG03X{X+radius}Y{Y}I{radius}J0D01*\nG03X{X-radius}Y{Y}I-{radius}J0D01*')
            assert re.findall(r'G54D(\d+)\*',text[:pos])[-1]=='10'
            assert text[:pos].rfind('G37*')>text[:pos].rfind('G36*')
            gap = radius/1e5-width/2-d/2
            assert math.isclose(gap,.40253)
            print(layer,x,'arc gap mm',round(gap,5))
