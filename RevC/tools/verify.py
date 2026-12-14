"""Read-only verification of the committed Rev C materials. Python stdlib."""
import csv
import hashlib
import json
from pathlib import Path
import zipfile

root = Path(__file__).resolve().parents[1]
if not __debug__:
    raise RuntimeError('Run verification without -O')


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def read_csv(path):
    with path.open(encoding='utf-8-sig') as file:
        return list(csv.DictReader(file))


def pcb(path):
    inside = False
    for line in path.read_text(encoding='utf8').splitlines():
        a, sep, b = line.partition('||')
        if not sep or not b.rstrip('|'):
            continue
        h = json.loads(a)
        value = json.loads(b.removesuffix('|'))
        if h['type'] == 'DOCHEAD':
            inside = value['docType'] == 'PCB'
        if inside:
            yield h, value


def check(name, count, pads):
    src = root / 'hardware'
    fab = root / 'fabrication' / name
    proof = root / 'verification' / name
    results = load(fab / 'verification.json')
    assert results['components'] == count and results['pads'] == pads
    assert results['drc']['state'] == 'passed' and results['filled'] > 0
    assert load(proof / 'ratlines.json')['total'] == 0 and not load(proof / 'drc.json')
    assert not load(proof / 'erc.json')['drc']
    assert not load(proof / 'geometry.json')['errors']
    epro = src / (name + '.epro')
    for path, expected in [(epro, results['epro']['sha256'])] + [
            (fab / f, digest) for f, digest in results['sha256'].items()]:
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, path
    for archive in (epro, fab / 'Gerber.zip'):
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
    bom = {ref.strip(): r['Supplier Part'] for r in read_csv(fab / 'BOM.csv')
           for ref in r['Designator'].split(',')}
    assert bom == {r['位号']: r['立创料号'] for r in read_csv(root / 'BOM.csv') if r['板卡'] == name}
    doc = list(pcb(src / name / 'pcb' / 'PCB1.epcb2'))
    designators = {v['parentId']: v['value'] for h, v in doc
                   if h['type'] == 'ATTR' and v['key'] == 'Designator'}
    assert len(designators) == len(bom) == count
    locations = {designators[h['id']]: [v['x'], v['y'], v['angle'], v['layerId']]
                 for h, v in doc if h['type'] == 'COMPONENT'}
    for ref, position in load(proof / 'lock.json')['locked'].items():
        assert locations[ref] == position, ref
    cpl = read_csv(fab / 'CPL.csv')
    assert len(cpl) == count and set(bom) == {r['Designator'] for r in cpl}
    for row in cpl:
        x, y, angle, layer = locations[row['Designator']]
        assert layer == 1 and row['Layer'] == 'T'
        assert (angle - float(row['Rotation'])) % 360 == 0
        for a, val in [('X', x), ('Y', y)]:
            assert abs(float(row['Ref ' + a].removesuffix('mm')) - val * .0254) < .002
    nets = []
    for h, v in doc:
        if h['type'] == 'PAD_NET':
            _, parent, pin, _ = json.loads(h['id'])
            nets.append((designators[parent], pin, v['padNet'] or ''))
    expected = load(proof / 'pad-diff.json')['rows']
    assert len(nets) == len(expected) == pads
    assert all(s == p == ("" if base == "-" else base) for ref, pin, s, p, base in expected)
    assert sorted(nets) == sorted((ref, pin, s) for ref, pin, s, *_ in expected)
    copper = load(proof / 'real.json')
    for kind, key, fields in [
            ('LINE', 'tracks', 'netName layerId startX startY endX endY width'),
            ('VIA', 'vias', 'netName centerX centerY holeDiameter viaDiameter')]:
        items = [[v[k] for k in fields.split()] for h, v in doc if h['type'] == kind]
        assert sorted(items) == sorted(copper[key])
    print(name, count, 'components,', pads, 'pads, hashes and saved PCB OK')


if __name__ == '__main__':
    check('PowerTrace-C', 34, 154)
    check('FaultBox-C', 26, 96)
