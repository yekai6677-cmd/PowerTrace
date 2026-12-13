"""Offline test of the five wishes plus the actual files on disk."""
import os,json,sys,subprocess,csv
from pathlib import Path
root=Path(__file__).resolve().parents[1]
os.chdir(root)
if not __debug__:raise SystemExit('Disable -O')
sys.stdout.reconfigure(encoding='utf8')
for case,test in json.loads(Path('examples/cases.json').read_text(encoding='utf8')).items():
    p=subprocess.run([sys.executable,'agent/wish.py',case],capture_output=True)
    plan=json.loads(p.stdout)
    if test['expect']=='blocked':
        assert p.returncode==2 and plan['status']=='blocked'
        print(case,plan['reasons'])
        continue
    assert not p.returncode and plan['action']==test['expect']
    full=json.loads(Path('build/plan.json').read_text(encoding='utf8'))
    variant=full['name']+('-B' if full['channels']==2 else '')
    base=Path('fabrication')/variant
    v=json.loads((base/'verification.json').read_text(encoding='utf8'))
    assert v['components']==test['parts']==len(full['parts'])
    assert full['dimensions_mm']==v['size_mm']
    with (base/'BOM.csv').open(encoding='utf-8-sig') as f:
        table={k.strip():r['Supplier Part'] for r in csv.DictReader(f) for k in r['Designator'].split(',')}
    assert {k:d['sku'] for k,d in full['parts'].items()}==table
    if 'DMA_bytes' in plan['specs']:
        assert plan['specs']['DMA_bytes']<=4096 and plan['specs']['flash_record_bytes']<=4096
    print(case,variant,v['components'],'OK')
subprocess.run(['node','tests/locks.js'],check=True)
subprocess.run([sys.executable,'tests/studio_test.py','-v'],check=True)
