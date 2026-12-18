"""Build a reproducible packet from the committed tree only. Python 3.10+."""
from hashlib import sha256
from pathlib import Path
import io
import subprocess
import sys
import zipfile

root = Path(__file__).resolve().parents[2]
if len(sys.argv) != 2:
    raise SystemExit("python -B RevF-R2/retest/package.py <new-zip-path>")
dst = Path(sys.argv[1]).resolve()
paths = ["RevF-R2", "RevF/App", "RevF/BOM.csv",
         "RevF/hardware/PowerTrace-F/pcb/PCB1.epcb2", "RevC/STM32/FaultBoxC",
         "RevC/STM32/PowerTraceC", "RevC/STM32/Images/FaultBoxC.*", "studio"]
archive = subprocess.check_output(["git", "archive", "--format=zip", "HEAD", "--", *paths], cwd=root)
with zipfile.ZipFile(io.BytesIO(archive)) as src:
    files = {p: src.read(p) for p in src.namelist() if not p.endswith("/")}
files["TASK.txt"] = files["RevF-R2/retest/TASK.txt"]
if any(sum(p.endswith(ext) for p in files) != 1 for ext in (".epro", ".eprj3")):
    raise ValueError("ambiguous project")
files["SHA256SUMS"] = "".join(sha256(files[p]).hexdigest()+"  "+p+"\n"
                              for p in sorted(files)).encode("utf-8")
dst.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(dst, "x") as out:
    for name in sorted(files):
        entry = zipfile.ZipInfo(name, (2026,12,18,0,0,0))
        out.writestr(entry, files[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
print("ZIP", sha256(dst.read_bytes()).hexdigest(), dst)
print("SHA256SUMS", sha256(files["SHA256SUMS"]).hexdigest(), len(files)-1, "files")
