"""Check the R2.1 baseline and compare every R2.1.1 HEX address against the BIN."""
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

if not __debug__:
    raise SystemExit("Run without -O")
here = Path(__file__).resolve().parent
subprocess.run([sys.executable, "-B", str(here.parent / "RevF-R2.1/retest/verify.py")], check=True)
image = here / "Images/PowerTrace-R2.1.1.bin"
binary = image.read_bytes()
assert sha256(binary).hexdigest() == "860c4cc2de18bf7a2f50ffb1bae583cc6d322159f56abbece1c76ddd27514e61"
assert sha256(image.with_suffix(".hex").read_bytes()).hexdigest() == "e54799fb4390114b13e2fc6eeae9059cff713c716e7a824784df4aceb6742910"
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
print("R211: R2.1 verified; BIN and HEX agree,",len(binary),"bytes")
