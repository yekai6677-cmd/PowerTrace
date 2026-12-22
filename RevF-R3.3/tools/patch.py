"""Build the pre-pour PCB candidate in a fresh project directory. Never patch in place."""
from pathlib import Path
import json
import shutil
import sys

def patch(source):
    lines = []
    section = ''
    edits = []
    def emit(h, d):
        lines.append(('||'.join(json.dumps(obj, ensure_ascii=False, separators=(',', ':')) for obj in (h, d)) + '|\n').encode())
    for raw in source.splitlines(keepends=True):
        if b'||{' not in raw:
            lines.append(raw)
            continue
        left, right = raw.split(b'||', 1)
        h, d = json.loads(left), json.loads(right.rstrip(b'|\r\n'))
        kind, uid = h['type'], h.get('id')
        if kind == 'DOCHEAD':
            section = d['uuid']
        if section == '287dc8e99fc92f20' and kind in ('FILL', 'POLY') and uid in ('e55', 'e56', 'e4', 'e5'):
            path = d['path'][0] if kind == 'FILL' else d['path']
            assert path[0] == 'CIRCLE' and abs(path[1]) == 114.17
            path[1] = round(2.89 / .0254, 4) * (1 if path[1] > 0 else -1)
        elif section == 'e68f22e609107597' and kind == 'PAD' and d['num'] in ('H1', 'H2'):
            assert not d['plated'] and not d['netName'] and d['hole']['width'] == d['hole']['height'] == 106.3
            x, y, ref = d['centerX'], d['centerY'], d['num']
            base = dict(partitionId='', groupId=0, locked=False, width=0.1, zIndex=d['zIndex'])
            for layer in (1, 2):
                key = '33edac00000000' + ref[1] + str(layer)
                emit(dict(h, type='REGION', id=key), dict(base, layerId=layer, regionType='PROHIBIT',
                     name=ref+'_clear', prohibitType=['COPPER'], path=[['CIRCLE', x, y, round(1.75 / .0254, 4)]]))
            h['type'] = 'FILL'
            d = dict(base, netName='', layerId=12, fillStyle='SOLID', path=[['CIRCLE', x, y, 53.15]],
                     isBridgingCopper=False, networkList=[], refs=[])
        elif kind == 'STRING' and 'R3.2' in d['text']:
            d['text'] = d['text'].replace('R3.2','R3.3')
        else:
            lines.append(raw)
            continue
        edits.append(uid)
        emit(h, d)
    assert len(edits) == 9, edits
    return b''.join(lines)

if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('python -B patch.py <R3.2-project-dir> <new-dir>')
    src, dest = map(Path, sys.argv[1:])
    file = Path('pcb/PCB1.epcb2')
    assert not dest.exists() and not dest.resolve().is_relative_to(src.resolve())
    data = patch((src / file).read_bytes())
    shutil.copytree(src, dest)
    (dest / file).write_bytes(data)
