"""Read-only audit of the pinned Rev E snapshot. No EDA calls."""
import json
import hashlib
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(root):
    folder = root / 'RevE/hardware/PowerTrace-E'
    def data(page, section):
        active = False
        for line in (folder / page).read_text('utf8').splitlines():
            head, sep, value = line.partition('||')
            if not sep:
                continue
            h = json.loads(head)
            payload = value.removesuffix('|')
            if h['type'] == 'DOCHEAD':
                active = json.loads(payload)['docType'] == section
            if active and payload:
                yield h, json.loads(payload)
    labels = {}
    counts = []
    for page in ('P1', 'P2'):
        sheet = {v['value']: v['parentId']
                 for h, v in data('sch/Schematic1/' + page + '.esch2', 'SCH_PAGE')
                 if h['type'] == 'ATTR' and v['key'] == 'Designator'}
        counts.append(len([x for x in sheet if x]))
        labels.update(sheet)
    check(len(labels) == 60 and None in labels and counts == [34, 25], 'schematic labels')
    pcb = Counter(h['type'] for h, _ in data('pcb/PCB1.epcb2', 'PCB'))
    for k, n in [('COMPONENT', 59), ('PAD_NET', 242), ('LINE', 389), ('VIA', 69)]:
        check(pcb[k] == n, k)
    with zipfile.ZipFile(root / 'RevE/fabrication/PowerTrace-E/Gerber.zip') as z:
        drill = z.read('Drill_PTH_Through.DRL').decode('utf8').splitlines()
    check('T02C0.80000' in drill, 'tool diameter')
    slots = [l for l in drill[drill.index('T02')+1:drill.index('T03')] if 'G85' in l]
    check(len(slots) == 4, 'plated slots')
    return dict(refs_by_page=counts, distinct_designator_keys=len(labels), null_key=True,
                components=pcb['COMPONENT'], pad_nets=pcb['PAD_NET'], tracks=pcb['LINE'],
                vias=pcb['VIA'], plated_slots_T02=slots)


if __name__ == '__main__':
    for line in (HERE / 'SHA256SUMS').read_text('utf8').splitlines():
        h, f = line.split('  ', 1)
        check(digest(HERE / f) == h, f)
    log = json.loads((HERE / 'events.json').read_bytes())
    native = json.loads((HERE / 'native.json').read_bytes())
    check(log['t0'] == log['t1'] and len(log['t0']) == 5, 'input hashes')
    check([e['seq'] for e in log['events']] == list(range(1, 55)), 'tool pairs')
    for f, h in log['t0'].items():
        check(digest(ROOT / 'RevE' / f) == h, f)
    check(native['copy_path_verified'] and native['closed'], 'session')
    for k in ['copy_before', 'copy_after', 'source_after']:
        check(native[k] == native['source_before'] and len(native[k]) == 6, k)
    for f, h in native['source_before'].items():
        check(digest(ROOT / f) == h, f)
    results = native['result']
    check(sorted(x['page'] for x in results['checks']) == ['P1', 'P2'], 'pages')
    check(all(x['consistent'] and x['diagnostics'] == [] for x in results['checks']), 'schematic')
    drc = results['drc']
    check(drc['state'] == 'passed' and drc['totalCount'] == drc['failedItems'] ==
          results['ratlines']['total'] == 0, 'PCB')
    check(audit(ROOT) == json.loads((HERE / 'review.json').read_bytes()), 'offline verification')
    print('OK: 54 tool pairs, 5 matched inputs, 6 unchanged project files, two pages, PCB and 4 slots.')
