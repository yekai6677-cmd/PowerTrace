"""Host HAL simulation, no physical device or time model."""
from pathlib import Path
import subprocess
import struct
import sys
import zlib
import tempfile

here = Path(__file__).resolve().parent
root = here.parents[1]
sys.path.insert(0, str(root / "studio"))
from trace import Decoder

if not __debug__:
    raise SystemExit("Disable -O")
work = root / "build/r2fw"
work.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(dir=work) as temp:
    exe = Path(temp) / "host.exe"
    r1 = Path(temp) / "r1.exe"
    compile_cmd = ["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-I", str(here), "-I", str(root/"RevC/STM32/PowerTraceC/App"),
                    str(here/"test.c"), "-o"]
    subprocess.run([*compile_cmd, str(r1), "-DBASELINE_R1"], check=True)
    subprocess.run([str(r1)], cwd=temp, check=True)
    subprocess.run([*compile_cmd, str(exe)], check=True)
    subprocess.run([str(exe), "r1"], cwd=temp, check=True)
    subprocess.run([str(exe)], cwd=temp, check=True)
    subprocess.run([str(exe), "reboot"], cwd=temp, check=True)
    nor = (Path(temp)/"nor.bin").read_bytes()
    assert nor[8192:12288] == (Path(temp)/"r1.bin").read_bytes()[8192:12288]
    for seq, size, tag in [(1, 24, b"CRC3"), (2, 20, b"CRC2")]:
        slot = nor[seq*4096:(seq+1)*4096]
        assert slot[20:24] == tag
        crc = zlib.crc32(slot[:size]+slot[32:4032])
        assert struct.unpack_from("<II", slot, 24) == (crc, crc ^ 0xffffffff)
    codec = Decoder()
    for line in (Path(temp)/"ch2.pt1").read_text("ascii").splitlines():
        trace = codec.line(line)
    assert trace.seq == 1 and trace.limit == 4500
    assert trace.rows == [(4990,4990)]*200 + [(4990,3327)]*50 + [(4990,4990)]*750
    print("OK: zlib CRC32, original Studio decoder, 1000 pairs after reboot")
