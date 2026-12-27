"""Compare archived little-endian SWD words with the published U4 binary."""
import hashlib
import re
from pathlib import Path

here = Path(__file__).resolve().parent
data = bytearray()
for name, size in (("17.txt", 32768), ("18.txt", 7352)):
    log = (here / name).read_text(encoding="utf-8")
    start = len(data)
    for addr, words in re.findall(r"^0x([0-9A-Fa-f]+) : ([0-9A-Fa-f ]+)$", log, re.M):
        if int(addr, 16) != 0x08000000 + len(data):
            raise SystemExit("Address mismatch")
        for word in words.split():
            data.extend(int(word, 16).to_bytes(4, "little"))
    if len(data) - start != size or not log.strip().endswith("exit 0"):
        raise SystemExit("Incomplete read")
if data != (here.parents[2] / "RevF-R3-Sync/Images/U4-R3.bin").read_bytes():
    raise SystemExit("Firmware mismatch")
print("PASS", len(data), "bytes", hashlib.sha256(data).hexdigest())
