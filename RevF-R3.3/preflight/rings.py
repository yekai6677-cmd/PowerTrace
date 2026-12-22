"""Gerber cross-check for R3.3 only. This does not issue fab approval."""
import json
import math
import re
from pathlib import Path
import sys
from zipfile import ZipFile
from check_fit import flashes

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'tools'))
import mechanical


def only(lights, x, y):
    shape, = [a for point, a in lights if math.dist(point, (x, y)) < .001]
    return shape


def pad_gaps(lands):
    """Compute top copper flash edge gaps, including contacts of the same part."""
    def shape(x, y):
        center, spec = next((pt, s) for pt, s in lands if math.dist(pt,(x*.0254,y*.0254)) < .003)
        typ, dims = spec.split(',')
        sizes = list(map(float, dims.split('X')))
        assert typ in ('R','O','C')
        r = 0 if typ == 'R' else min(sizes)/2
        return center, (sizes[0]/2-r, sizes[-1]/2-r), r

    def gap(a, b):
        p, u, r = a
        q, v, t = b
        return math.hypot(*(max(0,abs(x-y)-i-j) for x,y,i,j in zip(p,q,u,v))) - r - t

    groups = {1:[], 12:[]}
    board = json.loads((mechanical.EVIDENCE/'pcb-readback.json').read_bytes())['data']
    for ref, part in board.items():
        for pin, _, x, y, _, _, layer, _ in part['pads']:
            groups[layer].append((ref, pin, shape(x,y)))
    for label, _, x, y, _, hole in json.loads((mechanical.EVIDENCE/'free.json').read_bytes()):
        if label in ('TP1','TP2','TP3','TP5','TP6'):
            groups[12 if hole else 1].append((label,'pad',shape(x,y)))
    assert (len(groups[12]), len(groups[1])) == (28,223)
    pairs = sorted((gap(a,b), ref, pin, other, num) for ref,pin,a in groups[12]
                   for other,num,b in groups[1])
    for title, rows in [('all',pairs),('including test points',[p for p in pairs if p[1]!=p[3]]),
                        ('between parts',[p for p in pairs if p[1]!=p[3] and not any(x.startswith('TP') for x in (p[1],p[3]))])]:
        mm, ref, pin, other, num = rows[0]
        print(f'Top PTH-SMD ({title}) {ref}.{pin} to {other}.{num} = {mm:.5f} mm')
    assert pairs[0][0] > 0


def keepout(layer, suffix, npth):
    assert sorted(npth) == [(5.238, 5.16801, .6, .6), (11.018, 5.16801, .6, .6),
                            (35.052, 3.5814, 2.70002, 2.70002), (46.482, 36.83, 2.70002, 2.70002)]
    vertices = [(int(x)/1e5, int(y)/1e5) for x,y in re.findall(r'X(\d+)Y(\d+)D0[12]',layer)]
    for x, y, diameter, _ in npth:
        if diameter < 1:
            continue
        points = {(a-x,b-y) for a,b in vertices if math.hypot(a-x,b-y)<1.855}
        radii = [math.hypot(a,b) for a,b in points]
        angles = sorted(math.atan2(b,a) for a,b in points)
        assert min(radii) > 1.854 and len(points) >= 44
        step = max(b-a for a,b in zip(angles,angles[1:]+[angles[0]+math.tau]))
        margin = min(radii)*math.cos(step/2)-diameter/2
        assert margin > .499
        print(f'{suffix} X{x} NPTH to pour polygon >= {margin:.5f} mm')


def main():
    source = mechanical.GERBER
    _, plated, npth, _ = mechanical.read()
    with ZipFile(source) as z:
        vias = list(mechanical.holes(z.read('Drill_PTH_Through_Via.DRL').decode()))
        assert len(vias) == len(set(vias)) == 92 and set(vias) <= set(plated)
        assert len(plated) == len(set(plated)) == 120 and len(npth) == 4
        for suffix in ('.GTL', '.GBL'):
            layer = z.read(next(n for n in z.namelist() if n.endswith(suffix))).decode()
            keepout(layer,suffix,npth)
            lands = list(flashes(layer))
            if suffix == '.GTL':
                pad_gaps(lands)
            via, pin = [], []
            for hole in plated:
                x, y, w, h = hole
                kind, dims = only(lands, x, y).split(',')
                assert kind in ('C', 'R', 'O')
                sizes = [float(s) for s in dims.split('X')]
                ring = min(sizes[0]-w, sizes[-1]-h)/2
                (via if hole in vias else pin).append(ring)
            assert len(pin) == 28 and min(pin) >= .25999 and min(via) >= .17779
            for x, y, d, _ in npth:
                assert not any(math.dist(pt, (x, y)) < .001 for pt, _ in lands)
            print(f'{suffix} min pin ring {min(pin):.4f} mm / via ring {min(via):.4f} mm')
        mask = list(flashes(z.read('Gerber_TopSolderMaskLayer.GTS').decode()))
        x, y = 20.10994, 21.00097
        aperture = only(mask, x, y)
        assert aperture.startswith('RoundRect,')
        width, _, dy, _, dy2 = map(float, aperture.split(',')[1].split('X'))
        traces = json.loads((mechanical.EVIDENCE/'real.json').read_bytes())['tracks']
        assert ['SYNC', 1, 711, 874, 792, 874, 8] in traces
        assert ['SYNC', 1, 792, 827, 792, 874, 8] in traces
        pins = json.loads((mechanical.EVIDENCE/'pcb-readback.json').read_bytes())['data']['U4']['pads']
        assert any(p[:2] == ['24','SYNC'] and math.dist((x,y), (p[2]*.0254,p[3]*.0254)) < .003 for p in pins)
        gap = (874-4)*.0254 - (y + max(dy,dy2) + width/2)
        print(f'U4.24 SYNC mask to same-net horizontal trace {gap:.5f} mm')
        assert .236 < gap < .237
    print('120 plated (92 vias, 28 other), 4 NPTH. DFM findings remain open.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O')
    main()
