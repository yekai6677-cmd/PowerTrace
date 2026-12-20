"""Compare the released BIN, Intel HEX and linked vector for each R3 MCU."""
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from

images = Path(__file__).resolve().parent / "Images"
build = json.loads((images / "build.json").read_text(encoding="utf-8"))
if not __debug__:
    raise SystemExit("Run without -O")


def read_hex(path):
    data = bytearray()
    base = None
    lines = path.read_text(encoding="ascii").splitlines()
    assert lines[-1] == ":00000001FF"
    for line in lines[:-1]:
        assert line.startswith(":")
        row = bytes.fromhex(line[1:])
        assert len(row) == row[0] + 5 and sum(row) % 256 == 0
        offset = int.from_bytes(row[1:3], "big")
        if row[3] == 4:
            assert row[0] == 2 and not offset
            base = int.from_bytes(row[4:6], "big") << 16
        elif row[3] == 0:
            assert base is not None and base + offset == 0x08000000 + len(data)
            data.extend(row[4:-1])
        else:
            assert row[3] == 5 and row[0] == 4 and not offset
    return data


for chip, size, irq, handler in (("U4", 65536, 7, "EXTI4_15_IRQHandler"),
                                  ("U7", 32768, 16, "TIM3_IRQHandler")):
    info = build[chip]
    image = images / (chip + "-R3.bin")
    for suffix in (".bin", ".hex"):
        assert sha256(image.with_suffix(suffix).read_bytes()).hexdigest() == info["sha256"][suffix]
    raw = image.read_bytes()
    assert len(raw) == info["bin_bytes"] <= size
    assert read_hex(image.with_suffix(".hex")) == raw
    sp, reset = unpack_from("<II", raw)
    vector = unpack_from("<I", raw, (16 + irq) * 4)[0]
    assert 0x20000000 < sp <= 0x20002000 and sp % 8 == 0
    assert irq == info["irq"] and vector == int(info["symbols"][handler]["address"], 16)
    for addr in (reset, vector):
        assert addr & 1 and 0x08000000 < addr < 0x08000000 + size
    print(chip, info["mcu"], len(raw), "bytes, HEX/BIN and", handler, "OK")
