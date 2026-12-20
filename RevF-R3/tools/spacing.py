"""Check pad envelopes of different components, including same-net rectangles.

All distances are in mil. Uses saved native readback, not 3D part geometry.
"""
from itertools import combinations
from math import hypot
from pathlib import Path
import argparse
import json

proof = Path(__file__).resolve().parents[1] / 'verification' / 'PowerTrace-F-R3'


def bounds(pad):
    _, _, x, y, shape, rotation, *_ = pad
    if shape[0] not in {'RECT', 'OVAL', 'ELLIPSE'} or abs(rotation - 90 * round(rotation / 90)) > 1e-6:
        return None
    w, h = shape[1:3]
    if round(rotation) % 180:
        w, h = h, w
    return x, y, w / 2, h / 2


def clearance(first, second):
    x, y, rx, ry = first
    u, v, ru, rv = second
    dx, dy = abs(x-u)-rx-ru, abs(y-v)-ry-rv
    if min(dx, dy) <= 0:
        return max(dx, dy)
    return hypot(dx, dy)


def check(path):
    data = json.loads(path.read_bytes())['data']
    pairs = []
    skipped = set()
    for (a, one), (b, two) in combinations(data.items(), 2):
        for p in one['pads']:
            for q in two['pads']:
                u, v = bounds(p), bounds(q)
                if u is None:
                    skipped.add((a,p[0]))
                if v is None:
                    skipped.add((b,q[0]))
                if u is not None and v is not None:
                    pairs.append((clearance(u,v), a+'.'+p[0], b+'.'+q[0], p[1]==q[1]))
    gap, first, second, same = min(pairs)
    print(f'{len(data)} parts, {len(pairs)} pad pairs, {len(skipped)} nonstandard pads excluded')
    print(f'{first} to {second}: {gap:.2f} mil, same net = {same}')
    if gap < 6:
        raise SystemExit(2)
    if len(data) != 61 or any(ref != 'J1' for ref, _ in skipped):
        raise ValueError('Incomplete R3 placement data')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--first', action='store_true', help='check the rejected placement excerpt')
    args = ap.parse_args()
    check(proof / ('layout-first.json' if args.first else 'pcb-readback.json'))
