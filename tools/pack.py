"""Verify the saved EDA project and cross-check every BOM / CPL / pad row."""
from pathlib import Path
import csv, json, shutil, os, sys, subprocess, zipfile, hashlib
if not __debug__:
    raise RuntimeError('Enable Python assertions')
root=Path(__file__).resolve().parents[1]
os.chdir(root)
name=sys.argv[1]
project=os.getenv('PT_PROJECT',name)
base=Path(sys.argv[2])/project
delivery=Path(os.getenv('PT_OUT',str(root)))
ch=int(sys.argv[3]) if len(sys.argv)>3 else 1
variant=name+('-B' if ch==2 else '')
src=delivery/'hardware'/variant
out=delivery/'fabrication'/variant
b=Path('build')/name
sch,pcb=[json.loads((b/f'{a}.json').read_text(encoding='utf8')) for a in ['inspect','export']]
read=lambda k: json.loads(subprocess.check_output(['node','-p',k]).decode())
expected=read(f"JSON.stringify(require('./agent/design')('{name}',{ch}).parts)")
assert sch['saved'] and not sch['drc'] and not sch['overlaps']['overlaps']
assert pcb['drc']['state']=='passed' and pcb['errors']==pcb['open']==0
refs={p['props']['Designator']:p for p in json.loads(sch['netlist'])['components'].values()}
assert set(refs)==set(pcb['data'])==set(expected)
pads=0
for ref,p in refs.items():
    assert p['props']['Supplier Part']==expected[ref]['sku'],ref
    pins={n:d['net'] for n,d in p['pinInfoMap'].items()}
    actual=pcb['data'][ref]['pads']
    assert {a[0] for a in actual}==set(pins),ref
    for n,net,*_ in actual:
        target=expected[ref]['nets'].get(n,'')
        assert net==pins[n]==('' if target=='-' else target),(ref,n,net,pins[n],target)
    pads+=len(actual)
def table(k):
    return list(csv.DictReader((b/f'export-{k}').read_text(encoding='utf-16').splitlines(),delimiter='\t'))
bom,cpl=table('bom'),table('cpl')
assert len(cpl)==sum(int(r['Quantity']) for r in bom)==len(refs)
assert {r['Designator'] for r in cpl}==set(refs)
partnos={s.strip():r['Supplier Part'] for r in bom for s in r['Designator'].split(',')}
assert partnos=={r:p['sku'] for r,p in expected.items()}
for row in cpl:
    p=pcb['data'][row['Designator']]
    assert row['Layer']=='T' and (float(row['Rotation'])-p['angle'])%360<0.001
    for a in 'XY':
        assert abs(float(row['Ref '+a].removesuffix('mm'))-p[a.lower()]*0.0254)<0.002
with zipfile.ZipFile(b/'export-gerber') as z:
    assert z.testzip() is None
    layers={n.split('.')[-1] for n in z.namelist() if z.getinfo(n).file_size>100}
    assert set('GKO GTO GBO GTS GBS GTL GBL GTP DRL'.split())<=layers
    outline=z.read('Gerber_BoardOutlineLayer.GKO')
    size=(56,40) if name=='PowerTrace' else (50,35)
    for axis,value in zip('XY',size):
        assert (axis+str(value*100000)).encode() in outline,axis
assert (base/(project+'.eprj3')).exists()
shutil.copytree(base,src,ignore=shutil.ignore_patterns('eprj3-intro.md','*.lock','*.bak'),dirs_exist_ok=True)
def validate(f):
    p=subprocess.run([os.getenv('LCEDA_CLI','lceda-pro'),'format','validate','--file',str(f),'--max-problems','100'],capture_output=True)
    return json.loads(p.stdout)['value']
# The editor can elide UI defaults. Restore only those flagged by its own schema.
summary={}
for f in [src/'sch/Schematic1/P1.esch2',src/'pcb/PCB1.epcb2']:
    rows=f.read_text(encoding='utf8').splitlines()
    for issue in validate(f).get('problems',[]):
        if issue['code']=='COMPANION_MISSING' and 'CANVAS' in issue['message']:
            i=next(i for i,r in enumerate(rows) if '"type":"DOCHEAD"' in r and '"docType":"SCH_PAGE"' in r)
            rows.insert(i+1,next(r for r in rows if '"type":"CANVAS"' in r))
        elif issue['code']=='SCHEMA_REQUIRED':
            i=issue['fileLine']-1
            key=issue['field']
            head,data=rows[i].split('||',1)
            obj=json.loads(data[:-1])
            assert key not in obj and json.loads(head)['id']==issue['id']
            obj[key]={'preferenceConfig':'','display':True}[key]
            rows[i]=head+'||'+json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'|'
    f.write_text('\n'.join(rows),encoding='utf8',newline='\n')
    r=validate(f)
    assert r['ok'] and not r['summary']['warning'],r['summary']
    for item in r.get('problems',[]):
        if item['code']=='REF_UNVERIFIABLE':
            assert item['value'] in (src/(project+'.eprj3')).read_text(encoding='utf8')
    summary[f.name]=r['summary']
out.mkdir(parents=True,exist_ok=True)
for fname,t in [('BOM',bom),('CPL',cpl)]:
    with (out/(fname+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=t[0].keys())
        w.writeheader()
        w.writerows(t)
shutil.copyfile(b/'export-gerber',out/'Gerber.zip')
(delivery/'docs').mkdir(parents=True,exist_ok=True)
for k,s in [('preview-shot','pcb'),('inspect-png','sch')]:
    shutil.copyfile(b/k,delivery/'docs'/(variant+'-'+s+'.png'))
report=dict(board=variant,size_mm=size,components=len(refs),pads=pads,schematic=sch['drc'],overlaps=sch['overlaps']['overlaps'],drc=pcb['drc'],ratlines=pcb['open'],format=summary,gerber_layers=sorted(layers),sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in out.iterdir() if f.suffix in ('.zip','.csv')})
(out/'verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
print(variant,len(refs),pads,'OK')
