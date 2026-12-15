"""Check Rev E connectivity and a proposed panel harness. No EDA writes."""
from pathlib import Path
from itertools import product
import csv
import json
import math
import re

root = Path(__file__).resolve().parents[1] / "RevE"
proof = root / "verification/PowerTrace-E"
if not __debug__:
    raise RuntimeError("Disable -O")
board = json.loads((proof / "real.json").read_bytes())
pads = json.loads((proof / "pad-diff.json").read_bytes())["rows"]
nets = {f"{r}.{p}": n for r,p,_,n,_ in pads}
for key, group in {
    "IN1": "J4.1 J6.1 R7.1", "IN2": "J5.1 J6.4 R9.1",
    "OUT": "J6.2 J6.3 J7.1 R13.2 R14.1 R15.1",
    "GND": "J4.2 J5.2 J7.2 J9.2 Q1.2 Q2.2",
    "VBUS": "R13.1 U1.1 U6.1 U6.3", "DB": "J9.1 R15.2 Q2.3", "DA": "Q1.3 R14.2",
}.items():
    assert all(nets[p] == key for p in group.split()), key
def pinset(part):
    return {net for p,net in nets.items() if p.startswith(part+'.') and net}
assert pinset('U4') & pinset('U7') == {'GND'}
assert all(nets['U7.'+str(i+6)] == 'K'+str(i) for i in range(1,6))

def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))
parts = {r['位号']: r for r in csv_rows(root/'BOM.csv')}
cpl = {r['Designator']:r for r in csv_rows(root/'fabrication/PowerTrace-E/CPL.csv')}
def y(ref, field):
    return float(cpl[ref][field+' Y'].removesuffix('mm'))
def gap(ref1, ref2):
    assert cpl[ref1]['Pad X'] == cpl[ref2]['Pad X']
    return round(abs(y(ref2,'Pad') - (2*y(ref1,'Mid')-y(ref1,'Pad'))),3)

# Model only direct contacts, no leakage, ground isolation or switch faults.
# Each tuple is (common, external throw, internal throw).
harness = csv_rows(Path(__file__).with_name("panel.csv"))
poles = [tuple(r[key] for key in ("common","external","internal")) for r in harness]
assert len(poles) == 2
def check_paths(paths):
    groups = [{n} for n in ("EXT1","EXT2","IN1","IN2","OUT")]
    for left,right in paths:
        if right is None:
            continue
        touching = [g for g in groups if left in g or right in g]
        groups = [g for g in groups if g not in touching] + [set.union(*touching)]
    return not any(len(g & {"EXT1","EXT2","OUT"}) > 1 for g in groups)
states = {}
for a,b in product(('EXT','OPEN','TEST'), repeat=2):
    paths = []
    for (common, external, test),state in zip(poles,(a,b)):
        paths.append([nets[common], {'EXT':external,'OPEN':None,'TEST':nets[test]}[state]])
    assert check_paths(paths)
    assert [p[0] for p in paths] == ["IN1","IN2"]
    assert [p[1] for p in paths] == [
        {'EXT':'EXT1','OPEN':None,'TEST':'OUT'}[a],
        {'EXT':'EXT2','OPEN':None,'TEST':'OUT'}[b]]
    states[a+'/'+b] = paths
# Negative controls: direct feed via old J4/J5 or an overlapping switch.
for ch in (1,2):
    assert not check_paths(states['TEST/TEST'] + [(f'EXT{ch}',nets[f'J{ch+3}.1'])])
    assert not check_paths(states['EXT/EXT'] + [(f'IN{ch}','OUT')])

def resistance(ref):
    params = parts[ref]['参数']
    assert '功率:100mW' in params
    return int(re.search(r'阻值:(\d+)Ω',params)[1])
r13,r14,r15 = map(resistance,['R13','R14','R15'])
assert [r13,r14,r15] == [100,510,200]
lengths = {}
for layer in [1,2]:
    lengths[layer] = round(sum(math.hypot(a-c,b-d)*.0254
        for _,l,a,b,c,d,_ in board['tracks'] if l==layer),3)
grounds = [(x,y) for n,x,y,*_ in board['vias'] if n=='GND']
ends = {(a,b) for n,_,a,b,c,d,w in board['tracks'] if n=='GND'} | {
    (c,d) for n,_,a,b,c,d,w in board['tracks'] if n=='GND'}
print(json.dumps({
    'scope':'Rev E archive + hypothetical panel contacts, no hardware test',
    'layer_mm':lengths, 'vias':len(board['vias']), 'GND_vias':len(grounds),
    'GND_vias_on_track_ends':sum(xy in ends for xy in grounds),
    'centres_mm':{'J2_J8':round(y('J8','Mid')-y('J2','Mid'),3),
                  'J4_J6_nearest':gap('J4','J6'), 'J6_J5_nearest':gap('J6','J5')},
    'ideal_stiff_OUT12_VBUS5_W':{'R13':49/r13,'R14_Q1_on':round(144/r14,5),
                                 'R15_Q2_on_or_J9_closed':144/r15},
    'DNP_header_savings_CNY':sum(float(parts[r]['小计(元)']) for r in 'J4 J5 J6 J7 J9'.split()),
    'panel_contact_states':states
},indent=2))
