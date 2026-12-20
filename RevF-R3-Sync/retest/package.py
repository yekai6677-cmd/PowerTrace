"""Recreate the firmware-only review ZIP and its companion task sheet from Git."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import argparse
import subprocess
import zipfile

BASE = "db6478a42badf1bc13669c747f83500ec8d235ea"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BOARD = "RevF-R3/verification/PowerTrace-F-R3"
PATHS = [
    "RevF-R3-Sync",
    "RevC/STM32/PowerTraceC", "RevC/STM32/FaultBoxC",
    "RevF-R2/prepare.py", "RevF-R2/App", "RevF-R2/tests/main.h",
    "RevF-R2.1.1/App", "RevF-R2.1.1/tests/main.h", "RevF-R2.1.1/tests/test.c",
    "RevF-R2.1/PROTOCOL.md", "RevF-R3/DESIGN.md", "RevF-R3/BENCH.md",
    BOARD + "/schematic-netlist.json", BOARD + "/pcb-readback.json",
]


def packet():
    archive = subprocess.check_output(
        ["git", "archive", "--format=zip", BASE, "--", *PATHS], cwd=ROOT)
    with zipfile.ZipFile(BytesIO(archive)) as z:
        files = {n: z.read(n) for n in z.namelist() if not n.endswith(("/", ".uvoptx"))}
    for name in ("TASK.txt", "check_inputs.py"):
        files[name] = (HERE / name).read_text(encoding="utf-8").encode("utf-8")
    if any(n.endswith((".epro", ".eprj3", ".epcb2", ".esch2", ".exe")) for n in files):
        raise ValueError("Unexpected input")
    files["SHA256SUMS"] = "".join(
        f"{sha256(blob).hexdigest()}  {name}\n" for name, blob in sorted(files.items())
    ).encode("utf-8")
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new path ending in .zip")
    dst = parser.parse_args().output.resolve()
    note = dst.with_name(dst.stem + "-TASK.txt")
    if dst.suffix != ".zip" or dst.exists() or note.exists():
        parser.error("choose an unused .zip and companion -TASK.txt path")
    files = packet()
    dst.parent.mkdir(parents=True, exist_ok=True)
    # Stable container metadata, independent of checkout line endings and local clock.
    with zipfile.ZipFile(dst, "x") as z:
        for name, data in sorted(files.items()):
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    hashes = [
        f"唯一附件 {dst.name}，{dst.stat().st_size} 字节。",
        f"ZIP SHA-256  {sha256(dst.read_bytes()).hexdigest()}",
        f"清单含 {len(files)-1} 个文件，另有清单自身。",
    ]
    for name in ["SHA256SUMS", "TASK.txt", "check_inputs.py"] + [
            n for n in sorted(files) if n.endswith((".bin", ".hex"))]:
        hashes.append(f"{name}  {sha256(files[name]).hexdigest()}")
    header = "\n".join(hashes)
    with note.open("xb") as f:
        f.write((header + "\n\n").encode("utf-8") + files["TASK.txt"])
    print(header)


if __name__ == "__main__":
    main()
