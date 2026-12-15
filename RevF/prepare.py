"""Materialize a standalone Keil candidate, leaving Rev C/E untouched."""
from pathlib import Path
import argparse
import shutil

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path, help="new, unused project directory")
out = parser.parse_args().output.resolve()
base = here.parent / 'RevC/STM32/PowerTraceC'
if out.exists() or base.resolve() in out.parents:
    parser.error("use a new directory outside the source project")

def ignore(path, entries):
    skip = {name for name in entries if name.endswith(('.log', '.uvoptx'))}
    if Path(path).name == 'MDK-ARM':
        skip.update({'PowerTraceC', 'DebugConfig', 'Listings', 'Objects'})
    return skip

shutil.copytree(base, out, ignore=ignore)
for name in ['app.c', 'journal.h']:
    shutil.copyfile(here / 'App' / name, out / 'App' / name)
print(out / 'MDK-ARM/PowerTraceC.uvprojx')
