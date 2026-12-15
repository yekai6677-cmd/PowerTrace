"""Desktop-only test. Requires Python 3 and GCC. No EDA or board."""
import subprocess
import tempfile
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
root = here.parents[1]
sys.path.insert(0, str(root / "studio"))
from trace import Decoder

if not __debug__:
    raise SystemExit("Disable -O")
with tempfile.TemporaryDirectory() as temp:
    exe = Path(temp) / "host.exe"
    subprocess.run(["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-I", str(here), "-I", str(root/"RevC/STM32/PowerTraceC/App"),
                    str(here/"test.c"), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], cwd=temp, check=True)
    codec = Decoder()
    for line in (Path(temp)/"sample.pt1").read_text("ascii").splitlines():
        trace = codec.line(line)
    assert trace.seq == 51 and trace.metrics()[1:] == (20, False)
    print("Studio decoded 1000 pairs, ID 51, synthetic 20 ms")
