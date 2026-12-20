"""Python 3.10+. Validate the packet, then check only a fresh headless copy."""
from pathlib import Path
import json
import shutil
import time
import subprocess
import sys
import tempfile
from datetime import datetime
from check_inputs import check, files, PROJECT, ROOT, digest

if len(sys.argv)!=2 or not __debug__:
    raise SystemExit("python -B RevF-R3.1/retest/run_native.py <new-output-directory-outside-packet>")
out=Path(sys.argv[1]).resolve()
if out.is_relative_to(ROOT):
    raise SystemExit("Keep output outside the packet")
out.mkdir(parents=True,exist_ok=False)
def save(name,value):
    (out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def ensure(ok,what):
    if not ok:
        raise RuntimeError(what)
exe=shutil.which('lceda-pro')
ensure(exe,'lceda-pro not on PATH')
def invoke(name,*args):
    r=subprocess.run([exe,*args],capture_output=True,timeout=165)
    (out/(name+'.json')).write_bytes(r.stdout)
    if r.stderr:
        (out/(name+'.stderr.txt')).write_bytes(r.stderr)
    result=json.loads(r.stdout)
    ensure(r.returncode==0 and result.get('ok'),name+' failed: '+str(result.get('error')))
    return result['value']

original=check()
subprocess.run([sys.executable,'-B',str(ROOT/'tools/verify.py')],check=True)
report={'start':datetime.now().astimezone().isoformat(),'manifest':digest(ROOT/'SHA256SUMS'),
        'passed':False,'closed':False,'before':original}
save('run.json',report)
with tempfile.TemporaryDirectory(prefix='PowerTrace-F-') as tmp:
    project=Path(tmp)/'PowerTrace'
    shutil.copytree(PROJECT,project)
    path=(project/'PowerTrace.eprj3').resolve()
    ensure(files(project)==original,'copy differs')
    sid=None
    def owned(s):
        return (s.get('sessionId')==sid and s.get('origin')=='cli' and s.get('headless') is True
                and s.get('status')=='alive' and Path(s.get('path') or '.').resolve()==path)
    try:
        for file in sorted(project.rglob('*2')):
            x=invoke('format-'+file.stem,'format','validate','--file',str(file))
            ensure(x['ok'] and not x['summary']['warning'],file.name)
        prior=invoke('sessions-before','session','list')
        new=invoke('open','open','--path',path.as_posix(),'--headless')
        sid=new['sessionId']
        ensure(all(s.get('sessionId')!=sid for s in prior),'not a new session')
        # A new headless window can precede the project and its document binding.
        for attempt in range(12):
            time.sleep(1)
            if any(map(owned,invoke('sessions-own-'+str(attempt),'session','list'))):
                break
        else:
            raise RuntimeError('session binding mismatch')
        time.sleep(4)
        ensure(any(map(owned,invoke('sessions-ready','session','list'))),'session binding changed')
        invoke('mode','mode','query')
        info=invoke('doctor','doctor')
        ensure(info['connected'] and info['versionMatch'],'CLI version mismatch')
        r=invoke('native-raw','invoke','--session',sid,'--code-file',str(Path(__file__).with_name('native.js').resolve()),'--timeout','135000')
        ensure(r['schematicCount']==r['pcbCount']==61 and len(r['pinMap'])==246 and not r['diff'],'pin mismatch')
        ensure(r['netCount']==42 and len(r['checks'])==2,'network or page count')
        for page in r['checks']:
            ensure(page['consistent'] and not page['diagnostics'] and not page['scan']['overlaps'] and not page['scan']['uncheckedComponents'],'schematic check')
        drc=r['drc']
        ensure(drc['state']=='passed' and drc['totalCount']==0 and drc['failedItems']==0,'PCB DRC')
        ensure(r['ratlines']['total']==0 and not r['ratlines']['hasMore'],'ratlines')
        report['passed']=True
    finally:
        try:
            if sid and all(s.get('sessionId')!=sid for s in prior):
                if any(map(owned,invoke('sessions-check','session','list'))):
                    reply=invoke('close','session','close','--session',sid,'--destroy')
                    report['closed']=reply.get('status')=='closed'
        finally:
            report['after']=files(project)
            report['copyUnchanged']=report['after']==original
            report['finish']=datetime.now().astimezone().isoformat()
            report['passed']=report['passed'] and report['closed'] and report['copyUnchanged']
            save('run.json',report)
            ensure(check()==original,'original changed')
    ensure(report['passed'],'review run.json')
print('PASS: native check, independent copy unchanged, session closed')
