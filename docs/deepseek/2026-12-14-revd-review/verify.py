"""Check the saved files and trace only. Does not open an EDA session."""
import hashlib
import json
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def check(ok, name):
    if not ok:
        raise ValueError(name)


def run():
    for line in (HERE / 'SHA256SUMS').read_text('utf8').splitlines():
        expected, name = line.split('  ', 1)
        check(hashlib.sha256((HERE / name).read_bytes()).hexdigest() == expected, name)
    trace = json.loads((HERE / 'events.json').read_bytes())
    events = trace['events']
    check([e['seq'] for e in events] == list(range(1, 73)), 'tool pairs')
    check(len(events[2]['alive']) == 2 and all(s['path'] is None for s in events[2]['alive']), 'sessions')
    check([e['seq'] for e in events if e.get('exit_code')] == [8, 50], 'errors')
    hashes = trace['snapshot_sha256']
    check(len(hashes) == 8 and set(events[38]['files']) == {x for x in hashes if not x.endswith('.epro')}, 'files')
    check(events[38]['excerpt'].count('ok=True') == 7, 'format results')
    for path, h in hashes.items():
        check(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == h, path)
    d = ROOT / 'RevD/hardware'
    in_board = False
    valid, empty, names, nets = Counter(), Counter(), {}, {}
    for line in (d / 'PowerTrace-D/pcb/PCB1.epcb2').read_text('utf8').splitlines():
        head, sep, body = line.partition('||')
        if not sep:
            continue
        header = json.loads(head)
        kind = header['type']
        body = body.removesuffix('|')
        if kind == 'DOCHEAD':
            in_board = json.loads(body)['docType'] == 'PCB'
        if not in_board:
            continue
        if not body:
            empty[kind] += 1
            continue
        obj = json.loads(body)
        valid[kind] += 1
        if kind == 'ATTR' and obj.get('key') == 'Designator':
            names[obj['parentId']] = obj['value']
        if kind == 'PAD_NET':
            _, parent, pin, _ = json.loads(header['id'])
            nets[parent, pin] = obj.get('padNet', '')
    check((empty['COMPONENT'], empty['PAD_NET']) == (4, 8), 'empty records')
    check(len(names) == valid['COMPONENT'] == 59 and len(nets) == valid['PAD_NET'] == 242, 'inventory')
    pads = {(names[owner], num): net for (owner, num), net in nets.items()}
    check(pads['U4', '11'] == 'AN1' and pads['U4', '12'] == 'AN2', 'ADC')
    check([pads['J6', str(i)] for i in range(1, 5)] == ['IN1', 'OUT', 'OUT', 'IN2'], 'J6')
    with zipfile.ZipFile(d / 'PowerTrace-D.epro') as z:
        p = json.loads(z.read('project.json'))
        doc = z.read('PCB/' + p['boards']['Board1']['pcb'] + '.epcb')
        counts = Counter(json.loads(line)[0] for line in doc.splitlines() if line.strip())
    for kind, expected in {'COMPONENT':59, 'PAD_NET':242, 'LINE':341, 'VIA':67}.items():
        check(valid[kind] == counts[kind] == expected, kind)
    check(len(set(nets.values()) - {''}) == counts['NET'] == 40, 'nets')
    print('OK: 72 tool pairs, 8 hashes, 7 format results. Rev D: 59 components, 242 PAD_NET, 40 nets, 341 lines, 67 vias.')


if __name__ == '__main__':
    run()
