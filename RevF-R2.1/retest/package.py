"""Re-use exact, public R2 packet bytes and overlay only the separate R2.1 tree."""
from hashlib import sha256
import io
from pathlib import Path
import subprocess
import sys
import zipfile

root = Path(__file__).resolve().parents[2]
if len(sys.argv) != 2:
    raise SystemExit("python -B RevF-R2.1/retest/package.py <new-zip-path>")
dst = Path(sys.argv[1]).resolve()
base = (root/"docs/PowerTrace-RevF-R2-DeepSeek.zip").read_bytes()
if sha256(base).hexdigest() != "6f5aaa41b698208f8c39ad544e2df0174374f444fdc5f84a807a274227072f9a":
    raise ValueError("need the published R2 packet")
with zipfile.ZipFile(io.BytesIO(base)) as old:
    files = {n: old.read(n) for n in old.namelist() if n not in ("TASK.txt","SHA256SUMS")}
head = subprocess.check_output(["git","archive","--format=zip","HEAD","RevF-R2.1"], cwd=root)
with zipfile.ZipFile(io.BytesIO(head)) as src:
    files.update({n:src.read(n) for n in src.namelist() if not n.endswith("/")})
files["TASK.txt"] = files["RevF-R2.1/retest/TASK.txt"]
for ext in (".epro", ".eprj3"):
    if sum(p.endswith(ext) for p in files) != 1:
        raise ValueError("unexpected hardware revision")
files["SHA256SUMS"] = "".join(sha256(content).hexdigest()+"  "+name+"\n"
                              for name,content in sorted(files.items())).encode()
dst.parent.mkdir(exist_ok=True, parents=True)
with zipfile.ZipFile(dst, "x") as z:
    for name,content in sorted(files.items()):
        entry = zipfile.ZipInfo(name, (2026,12,18,0,0,0))
        z.writestr(entry, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
print("ZIP", sha256(dst.read_bytes()).hexdigest(), dst)
print("SHA256SUMS", sha256(files["SHA256SUMS"]).hexdigest(), len(files)-1, "files")
