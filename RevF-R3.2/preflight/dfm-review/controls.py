"""Local DFM controls only. Never fabricate these incomplete drill sets."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'fabrication/PowerTrace-F-R3.2/Gerber.zip'
DIGEST = 'fd8cadad4328279e19cb1bf4fefad8b25c54dfdb5b09d01791873f6711cf1fe1'
FULL = 'Drill_PTH_Through.DRL'
VIA = 'Drill_PTH_Through_Via.DRL'


def build(out):
    if out.is_relative_to(ROOT) or not __debug__:
        raise ValueError('Use a new directory outside RevF-R3.2 and enable assertions')
    assert sha256(SOURCE.read_bytes()).hexdigest() == DIGEST
    with ZipFile(SOURCE) as z:
        data = {p:z.read(p) for p in z.namelist()}
    lines = data[FULL].splitlines(keepends=True)
    ids = [i for i, row in enumerate(lines) if row.strip() in (b'T01', b'T02')]
    first, end = ids
    vias = lines[first+1:end]
    assert len(vias)==92 and [s.strip() for s in vias]==[s for s in data[VIA].splitlines() if s.startswith(b'X')]
    out.mkdir(parents=True, exist_ok=False)
    for count in (92, 0, 10):
        items = dict(data)
        del items[VIA]
        if count != 92:
            items[FULL] = b''.join(lines[:first] + (lines[first:first+1]+vias[:count] if count else []) + lines[end:])
        assert sum(t.startswith(b'X') for t in items[FULL].splitlines()) == 28+count
        dest = out/f'TEST-ONLY-{count}.zip'
        with ZipFile(dest,'x') as z:
            for k,v in items.items():
                info=ZipInfo(k)
                info.create_system=0
                z.writestr(info,v,compress_type=ZIP_DEFLATED)
        with ZipFile(dest) as z:
            assert {n:z.read(n) for n in z.namelist()} == items
        print(dest.name,sha256(dest.read_bytes()).hexdigest())


if __name__ == '__main__':
    if len(sys.argv)!=2:
        raise SystemExit("controls.py <new temporary directory>  TEST ONLY")
    build(Path(sys.argv[1]).resolve())
