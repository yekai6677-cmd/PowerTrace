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
sys.path.insert(0, str(here.parent))
import meter

if not __debug__:
    raise SystemExit("Disable -O")
work = root / "build/r211"
work.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(dir=work) as temp:
    exe = Path(temp) / "host.exe"
    r1 = Path(temp) / "r1.exe"
    flags = ["gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror"]
    compile_cmd = [*flags,
                    "-I", str(here), "-I", str(root/"RevC/STM32/PowerTraceC/App"),
                    str(here/"test.c"), "-o"]
    subprocess.run([*compile_cmd, str(r1), "-DBASELINE_R1"], check=True)
    subprocess.run([str(r1)], cwd=temp, check=True)
    subprocess.run([*compile_cmd, str(exe)], check=True)
    # End-to-end synthetic meter inputs -> Python -> actual C wire parser -> event.
    def exchange(*args):
        return subprocess.check_output([str(exe), *args], cwd=temp, text=True).splitlines()

    raw = exchange("dc")
    assert raw == ["DC,100,3261,0,3230,0", "DC,100,4959,0,4931,0", "DC,100,4072,0,4009,0"]
    rows = list(zip(("3300", "5000", "4100"), raw))
    # Bypass the PC check once to reproduce why an ACK is insufficient.
    assert meter.threshold(rows, "4940") == (4899, 4871)
    for a, b, armed in [(4949, 4921, 0), (4899, 4871, 3)]:
        ack, early, ready = exchange("headroom", meter.command(a, b))
        assert ack == f"SET,{a},{b}"
        assert early.startswith(f"R21,3,0,0,{a},{b},")
        assert ready.startswith(f"R21,3,{armed},0,{a},{b},")
    print("R211: both SET accepted, after 200 frames armed=0 (4990) vs 3 (4940)")
    limits = meter.threshold(rows, "4500")
    assert limits == (4460, 4431)
    wire = meter.command(*limits)
    assert wire.endswith("\n")
    before, ack, after, saved, trig, header = exchange("link", wire[:-1])
    assert "4500 / 4500" in meter.snapshot(before)
    assert ack == "SET,4460,4431" and "4460 / 4431" in meter.snapshot(after)
    assert saved == "SAVED,1,4449,4449,5000,1" and trig == "TRIG,1,1"
    assert header == "PT1,1,2,4460,10000,200,1000"
    print("R21: simulated meter to firmware: 4500 -> 4460/4431 mV, 4449 triggers only CH1")
    for scenario in ("precheckio", "slotfail", "slotretry", "stall", "partial", "limits"):
        subprocess.run([str(exe), scenario], cwd=temp, check=True)
    subprocess.run([str(exe), "r1"], cwd=temp, check=True)
    subprocess.run([str(exe)], cwd=temp, check=True)
    subprocess.run([str(exe), "reboot"], cwd=temp, check=True)
    for scenario in ("transient", "persistent"):
        subprocess.run([str(exe), scenario], cwd=temp, check=True)
    assert (Path(temp)/"protected.bin").read_bytes() == (Path(temp)/"nor.bin").read_bytes()
    for scenario in ("cutdata", "cutmagic", "payload", "prepared", "erase", "readback"):
        subprocess.run([str(exe), scenario], cwd=temp, check=True)
        state = "committed" if scenario == "readback" else "repair"
        subprocess.run([str(exe), state], cwd=temp, check=True)
        print("R211: reboot after", scenario, "->", state)
    print("R21: interrupted CH2 header never reappears as a legacy CH1")
    # Cross-boot both directions using the actual released R2 source and fixtures.
    legacy = root / "RevF-R2/tests"
    old = Path(temp) / "r2.exe"
    old_run = Path(temp) / "old"
    old_run.mkdir()
    subprocess.run([*flags, "-I", str(legacy), "-I", str(root/"RevC/STM32/PowerTraceC/App"),
                    str(legacy/"test.c"), "-o", str(old)], check=True)
    subprocess.run([str(old)], cwd=old_run, check=True, stdout=subprocess.DEVNULL)
    subprocess.run([str(old), "reboot"], cwd=temp, check=True)
    subprocess.run([str(exe), "reboot"], cwd=old_run, check=True)
    nor = (Path(temp)/"nor.bin").read_bytes()
    assert nor == (old_run/"nor.bin").read_bytes()
    assert (Path(temp)/"ch2.pt1").read_bytes() == (old_run/"ch2.pt1").read_bytes()
    # Check an actual R2.1 build in both directions, including unchanged sector bytes.
    previous = root / "RevF-R2.1/tests"
    prev = Path(temp) / "r21.exe"
    prev_run = Path(temp) / "prev"
    prev_run.mkdir()
    subprocess.run([*flags, "-I", str(previous), "-I", str(root/"RevC/STM32/PowerTraceC/App"),
                    str(previous/"test.c"), "-o", str(prev)], check=True)
    subprocess.run([str(prev)], cwd=prev_run, check=True, stdout=subprocess.DEVNULL)
    subprocess.run([str(prev), "reboot"], cwd=temp, check=True)
    subprocess.run([str(exe), "reboot"], cwd=prev_run, check=True)
    assert (prev_run/"nor.bin").read_bytes() == nor
    assert (prev_run/"ch2.pt1").read_bytes() == (Path(temp)/"ch2.pt1").read_bytes()
    print("R211: R2.1 and R2.1.1 cross-read both channels, same NOR and PT1")
    print("R211: R2 and R2.1.1 cross-read both channels and match NOR byte for byte")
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
