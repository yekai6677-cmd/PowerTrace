"""Make a separate Cube/HAL U4 diagnostic project without touching the recorder."""
from pathlib import Path
import shutil
import subprocess
import sys

here = Path(__file__).resolve().parent
if len(sys.argv) != 2:
    raise SystemExit("prepare.py NEW_DIRECTORY")
out = Path(sys.argv[1]).resolve()
if out.exists() or here.parents[1] in out.parents:
    raise SystemExit("Choose an unused path outside the repository")
subprocess.run([sys.executable, "-B", here.parents[1]/"RevF-R2/prepare.py", out], check=True)
shutil.copyfile(here/"app.c", out/"App/app.c")
project = out/"MDK-ARM/PowerTraceC.uvprojx"
text = project.read_text(encoding="utf-8")
key = "<OutputName>PowerTraceC</OutputName>"
if text.count(key) != 1:
    raise SystemExit("Unexpected Keil output name")
project.write_text(text.replace(key,"<OutputName>U4-U5-DIAG</OutputName>"), encoding="utf-8")
