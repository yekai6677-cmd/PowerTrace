"""Mechanical preflight specific to the R3.1 Gerber export. Dimensions in mm."""
import json
from math import dist, hypot
from pathlib import Path
import re
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
NAME = 'PowerTrace-F-R3.1'
EVIDENCE = ROOT / 'verification' / NAME
GERBER = ROOT / 'fabrication' / NAME / 'Gerber.zip'
MIL = .0254


def holes(text):
    if 'METRIC,LZ,0000.00000' not in text:
        raise ValueError('Check drill units')
    tools = dict(re.findall(r'^(T\d+)C([\d.]+)', text, re.M))
    for line in text.splitlines():
        if line in tools:
            width = float(tools[line])
        if line.startswith('X'):
            m = re.fullmatch(r'X([-\d.]+)Y([-\d.]+)(?:G85X([-\d.]+)Y([-\d.]+))?', line)
            x, y, u, v = m.groups()
            x, y, u, v = map(float, (x, y, u or x, v or y))
            if x != u:
                raise ValueError('Expected vertical slots')
            yield (x, (y+v)/2, width, abs(v-y)+width)


def openings(text):
    """Bottom mask D03 flashes. RoundRect and oval bounds conservatively enclosed."""
    if '%FSLAX45Y45*%' not in text or '%MOMM*%' not in text:
        raise ValueError('Check mask units')
    sizes = {}
    for line in text.splitlines():
        if line.startswith('%ADD'):
            code, shape, args = re.fullmatch(r'%ADD(\d+)(C|O|RoundRect),([^*]+)\*%', line).groups()
            w, *extra = map(float, args.split('X'))
            if shape == 'RoundRect':
                sizes[code] = (w+2*abs(extra[0]), w+2*abs(extra[1]), False)
            else:
                sizes[code] = (w, extra[0] if extra else w, shape == 'C')
        elif line.startswith('G54D'):
            size = sizes[line[4:-1]]
        elif line.startswith('G01X'):
            x, y = re.fullmatch(r'G01X(-?\d+)Y(-?\d+)D03\*', line).groups()
            yield (int(x)/100000, int(y)/100000, *size)


def read():
    with ZipFile(GERBER) as z:
        def layer(ext):
            return z.read(next(k for k in z.namelist() if k.endswith(ext))).decode()
        outline = layer('.GKO')
        assert '%FSLAX45Y45*%' in outline and '%MOMM*%' in outline
        assert all(s in outline for s in ['X0Y4722200', 'X5000000Y4722200', 'X4822200Y4900000'])
        edge = int(re.search(r'G01X177800Y(-?\d+)D01', outline)[1])/100000
        return (edge, list(holes(layer('Drill_PTH_Through.DRL'))),
                list(holes(layer('Drill_NPTH_Through.DRL'))), list(openings(layer('.GBS'))))


def main():
    edge, pth, npth, mask = read()
    assert edge == -.622 and len(mask) == 34
    slots = [p for p in pth if p[3] > p[2]]
    assert len(slots) == 6
    posts = sorted(p for p in npth if p[2] == .6)
    assert len(posts) == 2 and all(abs(p[1]-edge-5.79) < .001 for p in posts)
    assert abs(posts[1][0]-posts[0][0]-5.78) <= .05
    print(f'Board 50 x {49-edge:.3f} mm. J1 post pitch {posts[1][0]-posts[0][0]:.3f}, edge {posts[0][1]-edge:.3f}')
    data = json.loads((EVIDENCE/'pcb-readback.json').read_bytes())['data']
    for ref in ('J1', 'SW1'):
        for num, net, x, y, pad, angle, layer, hole in data[ref]['pads']:
            if layer != 12:
                continue
            cx, cy, width, length = min(pth, key=lambda p: dist(p[:2], (x*MIL, y*MIL)))
            assert dist((cx, cy), (x*MIL, y*MIL)) < .003 and angle == 0
            if ref == 'SW1' and int(num) <= 6:
                assert width == length == 1 and abs(cx-44.5516-(int(num)-2 if int(num)<=3 else int(num)-5)*2) < .003
                assert abs(cy-17.272-(-1.25 if int(num)<=3 else 1.25)) < .003
                continue
            if ref == 'J1':
                nominal = .60, (1.40 if num in ('2','3') else 1.70)
                assert abs(abs(cx-8.128)-4.325) < .003 and net == 'GND'
                assert abs(cy-edge-(2.11 if num in ('2','3') else 6.29)) < .003
            else:
                nominal = .90, 1.80
                assert abs(abs(cx-44.5516)-4.1) < .003 and abs(cy-17.272)<.003 and not net
            assert dist(nominal, (width,length)) < .001 and length >= 2*width-.0001
            # Nominal centered copper. Fabricator tolerances and plating are not measured.
            ring = min(pad[1]*MIL-width, pad[2]*MIL-length)/2
            assert ring >= .25 and dist([v*MIL for v in hole[1:]], (width,length)) < .001
            print(f'{ref}.{num} slot {width:.3f} x {length:.3f}  nominal ring {ring:.3f}')
    tracks = json.loads((EVIDENCE/'real.json').read_bytes())['tracks']
    assert ['VBUS',2,339,157,81,157,16] in tracks
    assert ['F33',2,434,1120,409,1095,12] in tracks and ['F33',2,409,1095,338,1095,12] in tracks
    _, _, x4, y4, p4, *_ = next(p for p in data['J1']['pads'] if p[0]=='4')
    assert 81 < x4 < 339
    clearance = (y4-157-8-p4[2]/2)*MIL
    assert clearance >= 6*MIL
    print(f'J1.4 to bottom VBUS {clearance:.3f}')
    tp, = [o for o in mask if o[:2] == (8.5852,27.813)]
    assert tp[2] == 1.9304 and tp[4]
    def gap(o):
        x, y, w, h, circle = o
        dx, dy = abs(tp[0]-x), abs(tp[1]-y)
        d = hypot(dx,dy)-w/2 if circle else hypot(max(dx-w/2,0),max(dy-h/2,0))
        return d-tp[2]/2
    neighbor = min((o for o in mask if o != tp),key=gap)
    assert neighbor[4] and gap(neighbor) >= 1.50
    ground = next(o for o in mask if o[:2]==(12.3952,24.384))
    print(f'TP8 mask diameter {tp[2]:.4f}, nearest opening {gap(neighbor):.3f}, J2.4 opening {gap(ground):.3f}')
    print('PASS design geometry only. Physical fit and fabricator DFM pending.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O')
    main()
