"""Verify only the supplied archive, never search the user's projects."""
from pathlib import Path
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[1]
NAME = 'hardware/PowerTrace-F-R3.3'
PROJECT = ROOT / NAME

def digest(file):
    return sha256(file.read_bytes()).hexdigest()

def files(path):
    return {f.relative_to(path).as_posix(): digest(f) for f in sorted(path.rglob('*')) if f.is_file()}

def check():
    manifest = ROOT / 'SHA256SUMS'
    entries = {}
    for line in manifest.read_text('utf-8').splitlines():
        expected, path = line.split('  ', 1)
        item = ROOT / path
        if not item.resolve().is_relative_to(ROOT) or item.is_symlink() or path in entries:
            raise ValueError(path)
        if not item.is_file() or digest(item) != expected:
            raise ValueError('missing or changed: ' + path)
        entries[path] = expected
    project = files(PROJECT)
    required = {'BOM.csv'} | {
        f.relative_to(ROOT).as_posix()
        for folder in ('docs','fabrication','hardware','verification')
        for f in (ROOT / folder).rglob('*') if f.is_file() and (folder!='docs' or f.suffix=='.png')
    }
    if set(entries)!=required:
        raise ValueError('unexpected manifest coverage: '+str(sorted(set(entries)^required)))
    if len(project)!=6 or any(entries.get(NAME+'/'+k)!=v for k,v in project.items()):
        raise ValueError("unexpected project files")
    print('SHA256 OK:',len(entries),'files; epro',entries[NAME+'.epro'])
    return project

if __name__=='__main__':
    check()
