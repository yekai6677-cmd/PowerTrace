"""Build on the R2 generator without changing any previous project."""
from pathlib import Path
import argparse
import shutil
import subprocess
import sys

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path, help="new standalone Keil directory")
dst = parser.parse_args().output.resolve()
if dst.exists() or any((here.parent/p) in dst.parents for p in
                       ("RevC", "RevD", "RevE", "RevF", "RevF-R2", "RevF-R2.1", here.name)):
    parser.error("choose a new path outside the archived source trees, e.g. build/PowerTraceR211")
subprocess.run([sys.executable, "-B", str(here.parent/"RevF-R2/prepare.py"), str(dst)], check=True)
for name in ("app.c", "journal.h"):
    shutil.copyfile(here/"App"/name, dst/"App"/name)
