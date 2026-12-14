"""Read-only verification of the committed Rev E materials. Python stdlib."""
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
    assert bom == {r['位号']: r['立创料号'] for r in read_csv(root / 'BOM.csv')}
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
    assert results['size_mm'] == [47, 49] and results['mismatches'] == 0
    assert all(not item['error'] and not item['warning'] for item in results['format'].values())
    rules = load(proof / 'lock.json')
    assert rules['rules'] == rules['commonRules'] == 16
    assert rules['commonPads'] == rules['oldPads'] == 242
    assert rules['commonLines'] == 41 and rules['commonVias'] == 7
    assert len(rules['moved']) == 55 and sorted(rules['locked']) == ['J1','R1','R2','U2']
    assert not rules['replacedPcb'] and not rules['replacedSch']
    assert len([r for r in read_csv(root / 'BOM.csv') if r['封装'] in ('R0603','C0603')]) == 32
    pages = load(proof / 'erc.json')
    for key, n in [('P1',34), ('P2',25)]:
        assert not pages[key]['overlaps'] and not pages[key]['uncheckedComponents']
        assert pages[key]['checkedCount'] == n
        assert (src / name / 'sch' / 'Schematic1' / (key + '.esch2')).is_file()
    # Compare the import archive itself against the saved board and the two sheet inventories.
    with zipfile.ZipFile(epro) as z:
        j = json.loads(z.read('project.json'))
        board = j['boards']['Board1']
        sch = board['schematic']
        sheets = j['schematics'][sch]['sheets']
        assert [p['name'] for p in sheets] == ['P1', 'P2']
        def rows(path):
            return [json.loads(s) for s in z.read(path).splitlines() if s.strip()]
        inventory = []
        for i, n in [(1,34), (2,25)]:
            ref = [r[4] for r in rows(f'SHEET/{sch}/{i}.esch')
                   if r[0] == 'ATTR' and r[3] == 'Designator' and r[4]]
            assert len(ref) == n
            inventory.extend(ref)
        assert sorted(inventory) == sorted(bom)
        p = rows('PCB/' + board['pcb'] + '.epcb')
        refs = {r[3]:r[8] for r in p if r[0]=='ATTR' and r[7]=='Designator'}
        assert {refs[r[1]]:[r[4],r[5],r[6],r[3]] for r in p if r[0]=='COMPONENT'} == locations
        assert sorted((refs[r[1]],r[2],r[3] or '') for r in p if r[0]=='PAD_NET') == sorted(nets)
        assert sorted(r[3:10] for r in p if r[0]=='LINE') == sorted(copper['tracks'])
        assert sorted([r[3], *r[5:9]] for r in p if r[0]=='VIA') == sorted(copper['vias'])
        assert [r[6] for r in p if r[0]=='POLY' and r[4]==11] == rules['outline']
        assert any(r[0]=='POURED' for r in p)
        assert any(r[0]=='POUR' and r[3:5]==['GND',2] for r in p)
        assert {'SWD A  v','SWD B  ^','IN1','IN2','OUT','CAL','HOLD','EXT INPUT','J6 OPEN'} <= {r[6] for r in p if r[0]=='STRING'}
        for r in p:
            if r[0]=='ATTR' and r[7]=='Designator':
                assert bool(r[10]) == (not r[8].startswith('K'))
    pins = {(ref,int(pin)):net for ref,pin,net in nets if ref!='J1'}
    for ref, order in {'J2':'V33 DIO CLK NRST GND', 'J8':'F33 FDIO FCLK FRST GND',
                      'J4':'IN1 GND', 'J5':'IN2 GND', 'J6':'IN1 OUT OUT IN2',
                      'J7':'OUT GND', 'J9':'DB GND', 'J3':'GND V33 SCL SDA'}.items():
        for pin, net in enumerate(order.split(), 1):
            assert pins[ref,pin] == net
    assert rules['pcbIdCount'] == 59 and rules['samePage1'] and rules['samePage2']
    assert round(rules['outline'][0][2]*0.0254, 4) == 49
    assert round(rules['outline'][0][3]*0.0254, 4) == 47
    assert all(locations[f'K{i}'][0] == 195 + (i-1)*365 for i in range(1,6))
    prev = root.parent / 'RevD'
    if prev.is_dir():
        assert (prev/'BOM.csv').read_bytes() == (root/'BOM.csv').read_bytes()
        source = prev/'hardware/PowerTrace-D'
        original = list(pcb(source/'pcb/PCB1.epcb2'))
        for page in ['P1.esch2', 'P2.esch2']:
            path = Path('sch/Schematic1') / page
            assert (src/name/path).read_bytes() == (source/path).read_bytes()
        def subset(records, key):
            return {h['id']:v for h,v in records if h['type'] == key}
        for key in ('RULE', 'PAD_NET'):
            assert subset(doc,key) == subset(original,key)
        base = subset(original, 'COMPONENT')
        now = subset(doc, 'COMPONENT')
        assert set(base) == set(now) and len(base)==59
        assert sorted(designators[k] for k in now if
                      any(now[k][a]!=base[k][a] for a in ('x','y','angle','layerId'))) == sorted(rules['moved'])
        for k in now:
            assert now[k]['angle'] == base[k]['angle'] and now[k]['layerId'] == 1
        for key,num in [('LINE',41), ('VIA',7)]:
            old = subset(original, key)
            assert sum(old.get(i)==v for i,v in subset(doc,key).items())==num
    prior = root.parent / 'RevC'
    if prior.is_dir():
        page = Path('sch/Schematic1/P1.esch2')
        assert (src / name / page).read_bytes() == (prior / 'hardware/PowerTrace-C' / page).read_bytes()
        rename = dict(V33='F33', DIO='FDIO', CLK='FCLK', NRST='FRST', LED='FLED')
        for board, old, new in [('PowerTrace-C','U4','U4'), ('FaultBox-C','U2','U7')]:
            old_rows = load(prior / 'verification' / board / 'pad-diff.json')['rows']
            for ref,pin,net,*_ in old_rows:
                if ref == old:
                    assert pins[new,int(pin)] == (rename.get(net,net) if new=='U7' else net)
    print(name, count, 'components,', pads, 'pads, hashes and saved PCB OK')


if __name__ == '__main__':
    check('PowerTrace-E', 59, 242)
