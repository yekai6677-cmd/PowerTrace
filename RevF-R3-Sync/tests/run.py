"""Host simulation only. Build outside the firmware and hardware trees."""
from pathlib import Path
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]
base = root / "RevC/STM32"
flags = ["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2"]
case = sys.argv[1] if len(sys.argv) == 2 else "all"
if case not in ("source", "receiver", "pair", "all"):
    raise SystemExit("run.py [source|receiver|pair]")
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "model.exe"
    source = [*flags, "-I", here/"source", "-I", base/"FaultBoxC/App", here/"source.c"]
    if case in ("source", "all"):
        subprocess.run([*source, "-DSOURCE_TEST", "-o", exe], check=True)
        subprocess.run([exe], cwd=tmp, check=True)
    if case != "source":
        recorder = [*flags, "-I", here/"receiver", "-I", base/"PowerTraceC/App", here/"receiver.c"]
        obj = Path(tmp)/"source.o"
        subprocess.run([*source, "-c", "-o", obj], check=True)
        subprocess.run([*recorder, obj, "-o", exe], check=True)
        for task in ("receiver", "pair"):
            if case in (task, "all"):
                subprocess.run([exe, task], cwd=tmp, check=True)
