"""Host simulation only. Build outside the firmware and hardware trees."""
from pathlib import Path
import subprocess
import sys
import struct
import zlib
import tempfile

if not __debug__:
    raise SystemExit("Run without -O")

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
                if task == "pair":
                    subprocess.run([exe, "burst"], cwd=tmp, check=True)
                    subprocess.run([exe, "reboot"], cwd=tmp, check=True)
                    data = (Path(tmp)/"slots.bin").read_bytes()
                    for i, tag in [(1, b"CRC4"), (2, b"CRC5")]:
                        slot = data[i*4096:(i+1)*4096]
                        assert slot[20:24] == tag
                        assert struct.unpack_from("<II", slot, 4032) == (i, i)
                        crc = zlib.crc32(slot[:24]+slot[32:4040])
                        assert struct.unpack_from("<II", slot, 24) == (crc, crc ^ 0xffffffff)
                    print("PASS zlib: metadata and 4000 payload bytes covered")
                    old = root/"RevF-R2.1.1/tests"
                    writer = Path(tmp)/"old.exe"
                    subprocess.run([*flags, "-I", old, "-I", base/"PowerTraceC/App",
                                    old/"test.c", "-o", writer], check=True)
                    subprocess.run([writer], cwd=tmp, check=True, stdout=subprocess.DEVNULL)
                    subprocess.run([exe, "old"], cwd=tmp, check=True)
