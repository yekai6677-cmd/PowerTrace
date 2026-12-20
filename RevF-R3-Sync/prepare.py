"""Build two new, separate Keil source trees. Never open or program a target."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

here = Path(__file__).resolve().parent
repo = here.parent
parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path, help="new project folder, e.g. build/R3Sync")
out = parser.parse_args().output.resolve()
if out.exists() or any(p.resolve() in out.parents for p in repo.glob("Rev*") if p.is_dir()):
    parser.error("Use a new directory outside the archived revisions")
out.mkdir(parents=True, exist_ok=False)
recorder, source = out / "U4", out / "U7"
subprocess.run([sys.executable, "-B", repo/"RevF-R2/prepare.py", recorder], check=True)
for name in ("app.c", "journal.h"):
    shutil.copyfile(here/"U4"/name, recorder/"App"/name)

def ignore(folder, names):
    skip = {x for x in names if x.endswith((".log", ".uvoptx", ".uvguix"))}
    if Path(folder).name == "MDK-ARM":
        skip.update({"DebugConfig", "Listings", "Objects", "FaultBoxC"})
    return skip

shutil.copytree(repo/"RevC/STM32/FaultBoxC", source, ignore=ignore)
shutil.copyfile(here/"U7/app.c", source/"App/app.c")
print(source/"MDK-ARM/FaultBoxC.uvprojx")
