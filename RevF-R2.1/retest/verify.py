"""Offline cross-check of the untouched R2 baseline and R2.1 Keil images."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

if not __debug__:
    raise SystemExit("Run without -O")
here = Path(__file__).resolve().parent
root = here.parents[1]
manifest = (here/"R2.sha256").read_bytes()
assert sha256(manifest).hexdigest() == "dc5a26c03864477a75b68ab7ad511afdc2ce23e05b2f23b143df308e2e0a18ff"
entries = manifest.decode("utf-8").splitlines()
assert len(entries) == 267
for line in entries:
    digest, name = line.split("  ",1)
    # The historical root TASK.txt duplicates the archived R2 task.
    file = root / ("RevF-R2/retest/TASK.txt" if name=="TASK.txt" else name)
    data = file.read_bytes()
    if sha256(data).hexdigest() != digest:
        assert name.startswith(("RevC/","studio/")) and file.suffix in (".c",".h",".s",".txt",".py")
        assert sha256(data.replace(b"\r\n",b"\n")).hexdigest() == digest, name
subprocess.run([sys.executable,"-B",str(root/"RevF-R2/tools/verify.py")],check=True)
image = here.parent/"Images/PowerTrace-R2.1.bin"
binary = image.read_bytes()
assert sha256(binary).hexdigest() == "22752f0e59af222cd950522b9955f121d5a3cf7211742ff0569983d37aafe92c"
assert sha256(image.with_suffix(".hex").read_bytes()).hexdigest() == "85bf39307bc9e7714b813e637ebf0c0d8f704d1550a7275ad3d48e3e1371473a"
# Compare every address in the actual Intel HEX, not just its file name.
base = None
program = bytearray()
lines = image.with_suffix(".hex").read_text("ascii").splitlines()
assert lines[-1] == ":00000001FF"
for line in lines:
    assert line.startswith(":")
    row = bytes.fromhex(line[1:])
    assert row[0]+5 == len(row) and sum(row)%256 == 0
    kind = row[3]
    if kind == 4:
        base = int.from_bytes(row[4:-1],"big") << 16
    elif kind == 0:
        assert base + int.from_bytes(row[1:3],"big") == 0x08000000 + len(program)
        program.extend(row[4:-1])
    else:
        assert kind in (1,5)
assert program == binary
print("R21: 267 R2 baseline entries verified; BIN and HEX agree,",len(binary),"bytes")
