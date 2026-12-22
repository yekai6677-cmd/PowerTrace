"""Read-only checks. Python 3.10+, standard library."""
from pathlib import Path
import json, sys, hashlib, zipfile
import mechanical as m
root=m.ROOT
sys.path.insert(0,str(root/'retest'))
from check_inputs import check, PROJECT
if not __debug__:
    raise SystemExit('Assertions required')
check()
def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def fixed(pcb):
    active=False
    for row in pcb.read_text('utf8').splitlines():
        if '||{' not in row:
            continue
        a,b=row.split('||',1)
        h,v=json.loads(a),json.loads(b.rstrip('|'))
        if h['type']=='DOCHEAD':
            active=v['uuid']=='e68f22e609107597'
        if active and h['type'] in ('LINE','VIA','COMPONENT','PAD_NET','RULE','POUR','POLY','PAD') and v.get('num') not in ('H1','H2'):
            yield h['type'],h['id'],v

pcb=PROJECT/'pcb/PCB1.epcb2'
fixed_set=sorted(fixed(pcb))
assert digest(fixed_set)=='1e038f8051327fa901d2054d568217ac8359d8d6d036d7b6b00ec87f55597d63'
for kind,count in [('COMPONENT',61),('VIA',92),('LINE',407),('PAD_NET',246)]:
    assert sum(t==kind for t,i,v in fixed_set)==count
old=root.parent/'RevF-R3.2/hardware/PowerTrace-F-R3.2'
sys.path.insert(0,str(root/'preflight'))
if old.exists():
    assert fixed_set==sorted(fixed(old/'pcb/PCB1.epcb2'))
    for f in (PROJECT/'sch').rglob('*.esch2'):
        assert f.read_bytes()==(old/f.relative_to(PROJECT)).read_bytes()
    from collections import Counter
    from check_fit import flashes
    previous = old.parents[1]/'fabrication'/old.name/'Gerber.zip'
    with zipfile.ZipFile(previous) as a, zipfile.ZipFile(m.GERBER) as b:
        for drill in ('Drill_PTH_Through.DRL','Drill_PTH_Through_Via.DRL'):
            assert sorted(m.holes(a.read(drill).decode()))==sorted(m.holes(b.read(drill).decode()))
        for side in ('Gerber_TopLayer.GTL','Gerber_BottomLayer.GBL'):
            before,after=[Counter(flashes(z.read(side).decode())) for z in (a,b)]
            assert before-after==Counter([((35.052,3.5814),'C,2.70002'),
                                          ((46.482,36.83),'C,2.70002')])
            assert not after-before
    print('R3.2 comparison: same schematic, locked objects and PTH. Only H1/H2 flashes removed.')
evidence=json.loads((m.EVIDENCE/'pcb-readback.json').read_bytes())
assert evidence['state']=='passed' and evidence['errors']==evidence['open']==0 and evidence['filled']==2
assert len(evidence['data'])==61 and sum(len(x['pads']) for x in evidence['data'].values())==246
with zipfile.ZipFile(PROJECT.parent/(PROJECT.name+'.epro')) as z:
    assert z.testzip() is None
m.main()
from rings import main as rings
rings()
print('PASS 61 components, 246 pins, 407 tracks, 92 vias. Geometry only.')
