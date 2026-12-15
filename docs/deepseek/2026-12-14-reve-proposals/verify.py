"""Offline design review. No EDA or hardware access."""
import math
import json
import re
import hashlib
from pathlib import Path
from collections import Counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def check(condition, name):
    if not condition:
        raise ValueError(name)


def calculate(root):
    proof = root / 'RevE/verification/PowerTrace-E'
    board = json.loads((proof / 'real.json').read_bytes())
    pins = {(r, n): p for r, n, _, p, _ in json.loads((proof / 'pad-diff.json').read_bytes())['rows']}
    check([pins['J6', str(i)] for i in range(1, 5)] == ['IN1', 'OUT', 'OUT', 'IN2'], 'J6')
    check(pins['J4', '1'] == pins['J6', '1'] and pins['J5', '1'] == pins['J6', '4'], 'inputs')
    check(pins['R13', '1'] == 'VBUS' and pins['R13', '2'] == 'OUT', 'R13')
    app = root / 'RevC/STM32/PowerTraceC/App'
    code = (app / 'app.c').read_text('utf8') + '\n' + (app / 'journal.h').read_text('utf8')
    defs = {k: int(v) for k, v in re.findall(r'#define (\w+) (\d+)u\b', code)}
    channels, points = defs['CHANNELS'], defs['POINTS']
    check(channels == 2 and points == 1000 and 'id & 1023u' in code, 'PT1')
    # Millimetres, bottom-left origin. Distance to finite line, including end caps.
    def hole(x, y, diameter):
        def line_gap(t):
            net, layer, ax, ay, bx, by, width = t
            dx, dy = bx - ax, by - ay
            u = ((x/.0254 - ax)*dx + (y/.0254 - ay)*dy) / (dx*dx + dy*dy or 1)
            u = min(1, max(0, u))
            return math.hypot(x - (ax + u*dx)*.0254, y - (ay + u*dy)*.0254) - width*.0127 - diameter/2
        def via_gap(t):
            net, vx, vy, drill, outer = t
            return math.hypot(x - vx*.0254, y - vy*.0254) - outer*.0127 - diameter/2
        line = min(board['tracks'], key=line_gap)
        via = min(board['vias'], key=via_gap)
        return dict(center_mm=[x, y], drill_mm=diameter, closest_track_mil=line,
                    track_edge_gap_mm=round(line_gap(line), 5), closest_via_mil=via,
                    via_edge_gap_mm=round(via_gap(via), 5), board_edge_gap_mm=round(y - diameter/2, 4))
    layers = Counter(v[1] for v in board['tracks'])
    check(layers == {1: 315, 2: 74} and len(board['vias']) == 69, 'geometry')
    rate = 10000 * channels * 2
    parallel = 33000*10000/(33000 + 10000)
    return dict(top_lines=layers[1], bottom_lines=layers[2], vias=len(board['vias']),
                H1=hole(35, 3.6, 3.2), H2=hole(40.3, 3.6, 2.7),
                inline_1k_ratio=round(43000/44000, 6),
                rc_kHz={str(nf):round(1e6/(2*math.pi*parallel*nf), 3) for nf in (1, 4.7)},
                bytes_s=rate, ten_minutes_bytes=600*rate, minimum_raw_link_baud_8N1=rate*10,
                uart_115200_max_bytes_s=115200//10, event_bytes=points*channels*2+defs['DATA_START'],
                sector_bytes=4096, event_ms=points/10, ring_bytes=defs['FRAMES']*channels*2,
                raw_ring_seconds=round(4194304/rate, 4), calibration_AB_event_slots=1024-2)


if __name__ == '__main__':
    for line in (HERE / 'SHA256SUMS').read_text('utf8').splitlines():
        h, rel = line.split('  ', 1)
        check(hashlib.sha256((HERE / rel).read_bytes()).hexdigest() == h, rel)
    check(calculate(ROOT) == json.loads((HERE / 'calculations.json').read_bytes()), 'recompute')
    trace = json.loads((HERE / 'events.json').read_bytes())
    check(len(trace['matched_at_archive']) == 5, 'input count')
    for rel, h in trace['matched_at_archive'].items():
        data = (ROOT / rel).read_bytes()
        if hashlib.sha256(data).hexdigest() == h:
            continue
        check(Path(rel).suffix in {'.json', '.c', '.h'}, rel)
        check(hashlib.sha256(data.replace(b'\r\n', b'\n')).hexdigest() == h, rel)
        print('Matches after CRLF to LF normalization only:', rel)
    check([e['seq'] for e in trace['events']] == list(range(1, 59)), 'sequence')
    check([e['seq'] for e in trace['events'] if e['tool_status'] == 'incomplete'] == [45, 46], 'incomplete')
    print('Verified 5 input hashes, 58 calls, 389 traces, 69 vias and Rev E storage calculations. Offline only.')
