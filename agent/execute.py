"""Run from repo root. CLI sessions are closed only when created here."""
from pathlib import Path
from contextlib import contextmanager
import time,json,os,subprocess,sys,shutil,uuid
root=Path(__file__).resolve().parents[1]
os.chdir(root)
exe=os.getenv('LCEDA_CLI','lceda-pro')
def cli(*args):
    proc=subprocess.run([exe,*args],capture_output=True,timeout=180)
    result=json.loads(proc.stdout)
    if not result['ok']: raise RuntimeError(result['error'])
    return result['value']

@contextmanager
def session(path=None):
    args=['open','--headless']
    if path:args+=['--path',path.as_posix()]
    t=cli(*args)
    if not t['headless']:raise RuntimeError('Expected a new CLI session')
    sid=t['sessionId']
    try:
        if path:
            probe=root/'build'/('probe-'+sid+'.js')
            probe.write_text('return Boolean((await eda.dmt_Project.getCurrentProjectInfo())?.uuid && (await eda.dmt_Board.getAllBoardsInfo())?.length)',encoding='utf8')
            for _ in range(25):
                if cli('invoke','--session',sid,'--code-file',str(probe)):break
                time.sleep(.4)
            else:raise RuntimeError('No active board after opening')
        yield sid
    finally:cli('session','close','--session',sid,'--destroy')

def generate(name,ch,work):
    if ch==2:
        original=Path(os.environ.get('PT_SOURCE',root/'hardware/PowerTrace')).resolve()
        path=work/'source'/name
        shutil.copytree(original,path)
        os.environ['PT_SOURCE']=str(original)
        project=name
    else:
        project=name+'-'+uuid.uuid4().hex[:8]
        with session() as sid:
            script=work/'new.js'
            script.write_text(f"""const roots=await eda.sys_FileSystem.getProjectsPaths()
if(!roots.length||!eda.sys_Environment.isHalfOfflineMode())throw Error('Use half-offline workspace')
const name='{project}'
const id=await eda.dmt_Project.createProject(name,name,undefined,undefined,'PowerTrace CLI',undefined,'eprj3')
if(!id)throw Error('createProject')
return roots""",encoding='utf8')
            roots=cli('invoke','--session',sid,'--code-file',str(script))
        path=next(Path(folder)/project for folder in roots if (Path(folder)/project/(project+'.eprj3')).exists())
    os.environ.update(PT_PROJECT=project,PT_OUT=str(work),PT_OPEN=(path/(project+'.eprj3')).as_posix())
    with session(path/(project+'.eprj3')) as sid:
        def step(a):
            print('>>',name,a,flush=True)
            subprocess.run(['node','agent/run.js',name,sid,a,str(ch)],check=True)
            r=json.loads(Path('build',name,a+'.json').read_text(encoding='utf8'))
            if a in ('generate','extend','inspect') and (not r['saved'] or r['drc'] or r['overlaps']['overlaps']):
                raise RuntimeError('Inspect schematic diagnostics')
        if ch==2:
            step('extend');step('append');step('expand')
            subprocess.run(['node','agent/route.js',name,'expand'],check=True)
            step('patch');step('mark')
        else:
            step('generate');step('import');step('place')
            subprocess.run(['node','agent/route.js',name],check=True)
            step('route');step('print')
        step('export');step('preview');step('inspect')
        subprocess.run([sys.executable,'tools/pack.py',name,str(path.parent),str(ch)],check=True)
    if ch==2:
        subprocess.run(['node','tests/locks.js',str(work/'hardware/PowerTrace-B')],check=True)
    print('Verified files',work)
if __name__=='__main__':
    from wish import plan, input_hash
    try:
        spec = json.loads((root/'build/plan.json').read_text(encoding='utf8'))
        if len(sys.argv) != 2 or spec.get('status') != 'ready':
            raise ValueError
        text = spec['wish']
        if not isinstance(text, str) or input_hash(text) != sys.argv[1]:
            raise ValueError
        expected = plan(text)
        expected['input_hash'] = input_hash(text)
        if spec != expected or expected['status'] != 'ready':
            raise ValueError
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        print(json.dumps({'status':'blocked','reasons':['计划过期、被拦截或内容已改变，请重新规划']},ensure_ascii=False))
        raise SystemExit(2)
    work=root/'build'/('run-'+uuid.uuid4().hex[:8])
    work.mkdir(parents=True)
    generate(spec['name'],spec['channels'],work)
