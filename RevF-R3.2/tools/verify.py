"""Read-only verification of the committed Rev F R3.2 materials. Python stdlib."""
import csv
import hashlib
import json
from pathlib import Path
import zipfile
from collections import Counter
from mechanical import main as check_mechanical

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


# R3.1 PCB1.epcb2. Retain this small reference even in the standalone packet.
# The tuples give layer, endpoints in mil and width in mil.
SYNC_R31 = {
    '801a3f4471c3bf64': (1, 961, 1343, 961, 1384, 8),
    'd0b09f1c0aa14bae': (2, 961, 1384, 961, 1296, 8),
    '7bfb31cb37e898c6': (2, 961, 1296, 890, 1225, 8),
    'b2c1c6fea0b8f42b': (2, 890, 1225, 890, 1110, 8),
    'b98cf20ee8bbaf36': (2, 890, 1110, 890, 975, 8),
    'f17cc7a4802b730c': (2, 890, 975, 865, 950, 8),
    '45c4b2debc79e5f8': (2, 865, 950, 840, 950, 8),
    'fd25aab0ea3d986a': (2, 840, 950, 805, 915, 8),
    '953962302a19fb74': (2, 805, 915, 805, 880, 8),
    '5002aab97e3bb579': (1, 792, 827, 792, 867, 8),
    '8924a5ca09d4bbef': (1, 792, 867, 805, 880, 8),
    '8b8ff5ae7f06ad6a': (1, 680, 837, 680, 843, 8),
    'e4d77f729970818b': (1, 680, 843, 704, 867, 8),
    '2d87b83b02e8812d': (1, 704, 867, 792, 867, 8),
}


def check_delta(doc, rules):
    fixed = sorted((h['type'], h['id'], v) for h, v in doc
                   if h['type'] in ('COMPONENT','VIA','RULE','PAD_NET','PAD','POLY')
                   or h['type']=='LINE' and v['netName']!='SYNC')
    # Undo only the three measured DN coordinate changes for the R3.1 digest.
    dn = {'c8978406f36972f6':'centerY', '0c311cd1729fcd99':'endY', 'd06b22ad43fb8f9b':'startY'}
    assert sum(i in dn for _,i,_ in fixed)==3
    for _,i,v in fixed:
        if i in dn:
            assert v['netName']=='DN' and v[dn[i]]==202
    fixed = [(t,i,dict(v, **{dn[i]:205}) if i in dn else v) for t,i,v in fixed]
    packed = json.dumps(fixed, sort_keys=True, separators=(',', ':')).encode()
    assert hashlib.sha256(packed).hexdigest() == '37d4f07164bc0a7c4d90fd6a00bc378e06e1aa7ae6e85c277c65fb03dcb9b595', 'R3.1 fixed PCB objects changed'
    fields = ('layerId','startX','startY','endX','endY','width')
    sync = {h['id']:tuple(v[k] for k in fields) for h,v in doc
            if h['type']=='LINE' and v['netName']=='SYNC'}
    before, after = Counter(SYNC_R31.values()), Counter(sync.values())
    assert before-after and after-before, 'SYNC geometry unchanged'
    for layer,x1,y1,x2,y2,width in (before-after)+(after-before):
        assert layer==1 and width==8, 'unexpected SYNC layer or width'
        assert 680<=min(x1,x2)<=max(x1,x2)<=805 and 827<=min(y1,y2)<=max(y1,y2)<=880, 'outside SYNC branch'
    common = sum(sync.get(i)==v for i,v in SYNC_R31.items())
    assert rules['commonLines'] == rules['baseLines'] - len(SYNC_R31) + common - 2 == 400
    print('SYNC R3.1 removed:', sorted((before-after).elements()))
    print('SYNC R3.2 added:', sorted((after-before).elements()))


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
    schematic = load(proof / 'schematic-netlist.json')['components']
    by_ref = {v['props']['Designator']: v for v in schematic.values()}
    assert {k:v['props']['Supplier Part'] for k,v in by_ref.items()} == bom
    source_pins = [(ref, pin, item['net']) for ref, part in by_ref.items()
                   for pin, item in part['pinInfoMap'].items()]
    assert sorted(nets) == sorted(source_pins)
    copper = load(proof / 'real.json')
    for kind, key, fields in [
            ('LINE', 'tracks', 'netName layerId startX startY endX endY width'),
            ('VIA', 'vias', 'netName centerX centerY holeDiameter viaDiameter')]:
        items = [[v[k] for k in fields.split()] for h, v in doc if h['type'] == kind]
        assert sorted(items) == sorted(copper[key])
    assert results['size_mm'] == [50, 49.622] and results['mismatches'] == 0
    assert all(not item['error'] and not item['warning'] for item in results['format'].values())
    rules = load(proof / 'lock.json')
    assert rules['rules'] == rules['commonRules'] == 16
    assert rules['oldPads'] == 246 and rules['commonPads'] == 246
    assert rules['commonVias'] == 91
    assert rules['baseComponents'] == rules['commonComponents'] == len(rules['locked']) == 61
    assert rules['baseLines'] == 406 and rules['baseVias'] == 92
    check_delta(doc, rules)
    assert len([r for r in read_csv(root / 'BOM.csv') if r['封装'] in ('R0603','C0603')]) == 32
    pages = load(proof / 'erc.json')
    for key, n in [('P1',35), ('P2',26)]:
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
        for i, n in [(1,35), (2,26)]:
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
        assert {'SWD  A   MAIN','SWD  B   TEST','CH1','CH2','OUT','CAL','HOLD','EXT    /    TEST'} <= {r[6] for r in p if r[0]=='STRING'}
        for r in p:
            if r[0]=='ATTR' and r[7]=='Designator':
                assert bool(r[10]) == (not r[8].startswith('K'))
    pins = {(ref,int(pin)):net for ref,pin,net in nets if ref!='J1'}
    for ref, order in {'D1':'GND ACT', 'D4':'GND FACT', 'D5':'EXT1 GND', 'D6':'EXT2 GND',
                      'C15':'V33 GND', 'C16':'F33 GND', 'R19':'SYNC_TX SYNC', 'R20':'V33 SYNC',
                      'J2':'DIO CLK NRST GND', 'J8':'FDIO FCLK FRST GND',
                      'J4':'EXT1 GND', 'J5':'EXT2 GND', 'SW1':'EXT1 IN1 OUT EXT2 IN2 OUT',
                      'J9':'DB GND'}.items():
        for pin, net in enumerate(order.split(), 1):
            assert pins[ref,pin] == net
    assert abs(rules['outline'][0][4]*.0254 - 49.622)<.0001
    assert round(rules['outline'][0][2]*0.0254, 4) == 49
    assert round(rules['outline'][0][3]*0.0254, 4) == 50
    assert all(locations[f'K{i}'][0] == 195 + (i-1)*365 for i in range(1,6))
    switch = {n: pins['SW1',n] for n in range(1,9)}
    assert switch == dict(enumerate(['EXT1','IN1','OUT','EXT2','IN2','OUT','',''],1))
    assert all(pins[r,i] == net for r,i,net in [
        ('R7',1,'IN1'), ('R9',1,'IN2'), ('R13',2,'OUT'), ('J9',1,'DB'),
        ('U4',24,'SYNC'), ('U7',1,'SYNC_TX'), ('U4',11,'AN1'), ('U4',12,'AN2')])
    assert {r for r,_,n in nets if n == 'EXT1'} == {'SW1','J4','D5'}
    assert {r for r,_,n in nets if n == 'EXT2'} == {'SW1','J5','D6'}
    assert {r for r,_,n in nets if n == 'OUT'} == {'SW1','R13','R14','R15'}
    assert {v['layerId'] for h,v in doc if h['type']=='POUR' and v['netName']=='GND'} == {1,2}
    assert sum(v[0]=='GND' for v in copper['vias']) >= 55
    loose = {v['num']:v for h,v in doc if h['type']=='PAD'}
    assert set(loose)=={'H1','H2','TP1','TP2','TP3','TP4','TP5','TP6','TP7','TP8','TP9'}
    for key in ('H1','H2'):
        v = loose[key]
        assert not v['plated'] and abs(v['hole']['width']*.0254-2.7)<.001
    for n,net in enumerate(('OUT','GND','VBUS','V33','GA','GB','LED','F33','SYNC'),1):
        v = loose['TP'+str(n)]
        assert v['netName']==net
        if n<=2:
            assert v['plated'] and v['hole']['width']==32 and v['layerId']==12
        else:
            assert v['hole'] is None and v['padType']=='TEST'
            assert v['layerId'] == (2 if n in (4,7,8,9) else 1)
    assert not {'R4','R5','J3'} & set(bom)
    assert pins['U4',45]==pins['U4',46]==''
    assert not {'SCL','SDA'} & set(pins.values())
    assert all(bom[r]=='C124378' for r in ('J2','J8'))
    assert [bom['R'+str(i)] for i in (13,14,15)]==['C22775','C23193','C8218']
    assert len({n for _,_,n in nets if n})==42
    for code, parts in [('C107365', ('C15','C16')), ('C2943978', ('D1','D4')), ('C85378', ('D5','D6')),
                        ('C21190', ('R19',)), ('C25804', ('R20',))]:
        assert all(bom[part]==code for part in parts)
    assert {(r,p) for (r,p), net in pins.items() if net=='SYNC'}=={('U4',24),('R19',2),('R20',2)}
    assert {(r,p) for (r,p), net in pins.items() if net=='SYNC_TX'}=={('U7',1),('R19',1)}
    assert len(copper['tracks'])==load(proof/'geometry.json')['segments'] and len(copper['vias'])==load(proof/'geometry.json')['vias']
    assert all(z==1 for n,z,*_ in copper['tracks'] if n in ('AN1','AN2'))
    with zipfile.ZipFile(epro) as z:
        footprint = rows('FOOTPRINT/287dc8e99fc92f20.efoo')
        usb = {r[5]:r for r in footprint if r[0]=='PAD'}
        contact_pads = [a for a in usb.values() if a[4] == 1]
        assert len(contact_pads) == 12 and all(a[17] == 1 for a in contact_pads)
        posts = [r[7][0] for r in footprint if r[0]=='FILL' and r[4]==12]
        assert len(posts)==2 and posts[0][2]==posts[1][2]
        wide = {'A1B12','B1A12','A4B9','B4A9'}
        assert wide <= {a[5] for a in contact_pads}
        paste = [r for r in footprint if r[0]=='FILL' and r[4]==7]
        for a in contact_pads:
            assert a[8]==0 and a[10][0]=='RECT', a[5]
            assert not paste and a[19] == 2 and a[9] == ['ROUND',0.03937,0.03937], a[5]
            width, length = (d*.0254 for d in a[10][1:3])
            assert abs(width-(.60 if a[5] in wide else .30))<.001
            assert abs(length-1.14)<.001
            assert abs((a[7]-posts[0][2])*.0254-1.07)<.001, a[5]
        outline = [r[6] for r in rows('FOOTPRINT/6349713f7850cfe3.efoo') if r[0] == 'POLY' and r[4] == 3]
        assert sum(126 in line or -126 in line for line in outline) == 8
        for k in ('1','2','3','4'):
            length = 1.4 if k in ('2','3') else 1.7
            hole = usb[k][9]
            assert hole[0]=='SLOT' and abs(hole[1]*.0254-length)<.001
            assert abs(hole[2]*.0254-.6)<.001 and usb[k][14] == 90
        silk = {r[6] for r in p if r[0]=='STRING'}
        assert {'R3.2','POWERTRACE  /  F R3.2','REV F R3.2 / USB'} <= silk
        assert all('R3.1' not in s for s in silk)
        assert [4,174,1095,'TP8  F33'] in [r[3:7] for r in p if r[0]=='STRING']
        sw = {r[5]:r for r in rows('FOOTPRINT/93a5c7687c142912.efoo') if r[0]=='PAD'}
        assert abs((sw['8'][6]-sw['7'][6])*.0254-8.2)<.001
        for k in ('7','8'):
            assert sw[k][9][0]=='SLOT' and sw[k][14]==90 and sw[k][10][0]=='OVAL'
            dims = sw[k][9][1:3] + sw[k][10][1:3]
            assert all(abs(d*.0254-mm)<.001 for d,mm in zip(dims,(2,1,1.56,2.56)))
        assert all(abs(sw[str(i)][6]*.0254-x)<.002 for i,x in enumerate([-2,0,2]*2,1))
    with zipfile.ZipFile(fab/'Gerber.zip') as z:
        for fn in z.namelist():
            assert b'NaN' not in z.read(fn) and b'Infinity' not in z.read(fn), fn
        plated=z.read('Drill_PTH_Through.DRL').decode().splitlines()
        plain=z.read('Drill_NPTH_Through.DRL').decode().splitlines()
        assert 'T02C2.70002' in plain
        assert {'X35.052Y3.5814','X46.482Y36.83'} <= set(plain[plain.index('T02'):])
        outline=z.read('Gerber_BoardOutlineLayer.GKO')
        assert b'X5000000' in outline and b'Y4900000' in outline and b'Y-62200D01' in outline
        for label,v in loose.items():
            if not label.startswith('TP'):
                continue
            xy = ('X%dY%d' % (v['centerX']*2540, v['centerY']*2540)).encode()
            for side,ext,layer in [('Top','GT',1),('Bottom','GB',2)]:
                assert (xy in z.read('Gerber_'+side+'SolderMaskLayer.'+ext+'S')) == (v['layerId'] in (layer,12)), label
                assert xy not in z.read('Gerber_'+side+'PasteMaskLayer.'+ext+'P'), label
        assert 'T03C0.81280' in plated
        assert set(plated[plated.index('T03')+1:plated.index('T04')])=={'X47.244Y29.8196','X47.244Y32.3596'}
    check_mechanical()
    old=root.parent/'RevF-R3.1/hardware/PowerTrace-F-R3.1/pcb/PCB1.epcb2'
    if old.exists():
        baseline=list(pcb(old))
        for kind,key in [('LINE','commonLines'),('VIA','commonVias'),('PAD_NET','commonPads'),('RULE','commonRules'),('COMPONENT','commonComponents')]:
            before={h['id']:v for h,v in baseline if h['type']==kind}
            after={h['id']:v for h,v in doc if h['type']==kind}
            assert sum(after.get(i)==v for i,v in before.items())==rules[key],key
    print(name, count, 'components,', pads, 'pads, hashes and saved PCB OK')


if __name__ == '__main__':
    check('PowerTrace-F-R3.2', 61, 246)
