"""Generate a diagnostic ZIP only. No alteration of the archived fabrication package."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'tools'))
import mechanical


def generate(destination):
    if hashlib.sha256(mechanical.GERBER.read_bytes()).hexdigest() != 'bba9331ac5c0e62a4ff8589338c7a610a190944f3a7c3b4cdcf1846c1fbd627c':
        raise ValueError('Recheck drill memberships on a changed export')
    via = 'Drill_PTH_Through_Via.DRL'
    with ZipFile(mechanical.GERBER) as source:
        def holes(name):
            return list(mechanical.holes(source.read(name).decode()))
        plated = holes('Drill_PTH_Through.DRL')
        subset = holes(via)
        nonplated = holes('Drill_NPTH_Through.DRL')
        if not (len(plated) == len(set(plated)) == 120 and len(subset) == 92
                and set(subset) == {h for h in plated if h[2] == .3048}
                and len(nonplated) == 4):
            raise ValueError('Drill set mismatch')
        with ZipFile(destination, 'x', ZIP_DEFLATED) as out:
            for name in sorted(source.namelist()):
                if name == via or name.endswith(('.GDD', '.GDL', '.json', '.txt')):
                    continue
                out.writestr(name, source.read(name))
        with ZipFile(destination) as review:
            if len(review.namelist()) != 11 or any(review.read(n) != source.read(n) for n in review.namelist()):
                raise ValueError('Layer contents changed')
    print('DFM test only: 11 unchanged files, 120 plated including 92 vias, 4 NPTH')


if __name__ == '__main__':
    generate(Path(sys.argv[1]))
