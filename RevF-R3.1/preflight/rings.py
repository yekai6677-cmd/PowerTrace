"""Gerber cross-check for R3.1 only. This does not issue fab approval."""
import hashlib
import json
import math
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


def main():
    source = mechanical.GERBER
    for p, expected in [
        (source, 'bba9331ac5c0e62a4ff8589338c7a610a190944f3a7c3b4cdcf1846c1fbd627c'),
        (HERE/'DFM-A.pdf', '6416aec19e324c8384f6d538a1cfbd2c7ef896eaf3e28e399d34c53fc1ae044e'),
        (HERE/'DFM-B.pdf', '59825dce95f7d5aea45cc1e0c68d58869fa5649f6ff4494c0f707ef7ffd24acd'),
    ]:
        if hashlib.sha256(p.read_bytes()).hexdigest() != expected:
            raise ValueError(p.name)
    _, plated, npth, _ = mechanical.read()
    with ZipFile(source) as z:
        vias = list(mechanical.holes(z.read('Drill_PTH_Through_Via.DRL').decode()))
        assert len(vias) == len(set(vias)) == 92 and set(vias) <= set(plated)
        assert len(plated) == len(set(plated)) == 120 and len(npth) == 4
        for suffix in ('.GTL', '.GBL'):
            lands = list(flashes(z.read(next(n for n in z.namelist() if n.endswith(suffix))).decode()))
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
                if d > 2:
                    assert only(lands, x, y) == 'C,2.70002'
                else:
                    assert not any(math.dist(pt, (x, y)) < .001 for pt, _ in lands)
            print(f'{suffix} min pin ring {min(pin):.4f} mm / via ring {min(via):.4f} mm')
        mask = list(flashes(z.read('Gerber_TopSolderMaskLayer.GTS').decode()))
        x, y = 20.10994, 21.00097
        aperture = only(mask, x, y)
        assert aperture.startswith('RoundRect,')
        width, _, dy, _, dy2 = map(float, aperture.split(',')[1].split('X'))
        traces = json.loads((mechanical.EVIDENCE/'real.json').read_bytes())['tracks']
        assert ['SYNC', 1, 704, 867, 792, 867, 8] in traces
        assert ['SYNC', 1, 792, 827, 792, 867, 8] in traces
        pins = json.loads((mechanical.EVIDENCE/'pcb-readback.json').read_bytes())['data']['U4']['pads']
        assert any(p[:2] == ['24','SYNC'] and math.dist((x,y), (p[2]*.0254,p[3]*.0254)) < .003 for p in pins)
        gap = (867-4)*.0254 - (y + max(dy,dy2) + width/2)
        print(f'U4.24 SYNC mask to same-net horizontal trace {gap:.5f} mm')
        assert .058 < gap < .059
    print('120 plated (92 vias, 28 other), 4 NPTH. DFM findings remain open.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O')
    main()
