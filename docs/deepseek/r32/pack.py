"""Build a standalone R3.2 review packet. No Git, network or EDA operations."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from check_inputs import check

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REV = "RevF-R3.2"
NAME = "PowerTrace-F-R3.2"
STEM = "PowerTrace-RevF-R3.2-DeepSeek"
EPRO = f"{REV}/hardware/{NAME}.epro"
GERBER = f"{REV}/fabrication/{NAME}/Gerber.zip"
PRIVATE = re.compile(rb"(?i)[a-z]:[/\\]+Users[/\\]|/(home|Users)/|[\w.-]+@[\w.-]+\.[a-z]{2,}|(?:access[_-]?token|api[_-]?key)\s*[:=]")


def digest(data):
    return sha256(data).hexdigest()


def read(base, name):
    if not re.fullmatch(r"[\w.-]+(?:/[\w.-]+)*", name) or set(name.split("/")) & {"..", "."}:
        raise ValueError(f"invalid path: {name}")
    path = base / name
    if path.resolve() != path or not path.is_file():
        raise ValueError(f"missing or linked file: {name}")
    data = path.read_bytes()
    if PRIVATE.search(data):
        raise ValueError(f"check private data: {name}")
    if name.endswith((".zip", ".epro")):
        with ZipFile(BytesIO(data)) as archive:
            for entry in archive.infolist():
                if PRIVATE.search(entry.filename.encode()) or PRIVATE.search(archive.read(entry)):
                    raise ValueError(f"check private data inside {name}")
    return data


def revision(folder):
    # Take the exact published design manifest plus named review dependencies.
    base = ROOT / folder
    manifest = read(base, "SHA256SUMS")
    files = {"SHA256SUMS": manifest}
    for row in manifest.decode("utf-8").splitlines():
        expected, name = row.split("  ", 1)
        if name in files:
            raise ValueError(f"duplicate manifest entry: {name}")
        data = read(base, name)
        if digest(data) != expected:
            raise ValueError(f"stale manifest: {folder}/{name}")
        files[name] = data
    for name in ("README.md", "CHECKLIST.md", "DESIGN.md", "COST.md", "BOM.csv", "meter.html",
                 "tools/verify.py", "tools/mechanical.py", "tools/cost.py", "tools/check_meter.js",
                 "retest/check_inputs.py", "retest/run_native.py", "retest/native.js",
                 "preflight/basket.py", "preflight/order.csv", "preflight/prices.csv",
                 "preflight/purchase.md", "preflight/README.md", "preflight/check_fit.py"):
        if name not in files:
            files[name] = read(base, name)
    for name in ("fit-A4.pdf", "preflight/fit.md", "preflight/fit-results.json",
                 "preflight/DFM.pdf", "preflight/DFM-A.pdf", "preflight/DFM-B.pdf",
                 "runs/README.md", "runs/native-raw.json", "runs/run.json",
                 "runs/mask_audit.py", "runs/mask.txt", "runs/mechanical.txt"):
        if (base / name).is_file() and name not in files:
            files[name] = read(base, name)
    return {f"{folder}/{k}": v for k, v in files.items()}


def main():
    files = revision(REV) | revision("RevF-R3.1")
    for name in ("RevF-R3/hardware/PowerTrace-F-R3/pcb/PCB1.epcb2", "RevF-R3/BENCH.md"):
        files[name] = read(ROOT, name)
    for name in [
 "RevF-R3-Sync/README.md",
 "RevF-R3-Sync/PROTOCOL.md",
 "RevF-R3-Sync/U4/app.c",
 "RevF-R3-Sync/U4/journal.h",
 "RevF-R3-Sync/U7/app.c",
 "RevF-R3-Sync/tests/run.py",
 "RevF-R3-Sync/tests/receiver.c",
 "RevF-R3-Sync/tests/source.c",
 "RevF-R3-Sync/tests/receiver/main.h",
 "RevF-R3-Sync/tests/source/main.h",
 "RevC/STM32/PowerTraceC/App/app.h",
 "RevC/STM32/PowerTraceC/App/detector.h",
 "RevC/STM32/PowerTraceC/App/screen.h",
 "RevC/STM32/PowerTraceC/App/journal.h",
 "RevC/STM32/FaultBoxC/App/app.h",
 "RevC/STM32/FaultBoxC/App/pulse.h",
 "RevF/App/app.c",
 "RevF/App/journal.h",
 "RevF-R2/tests/main.h",
 "RevF-R2.1.1/App/app.c",
 "RevF-R2.1.1/App/journal.h",
 "RevF-R2.1.1/tests/main.h",
 "RevF-R2.1.1/tests/test.c"
]:
        files[name] = read(ROOT, name)
    for name in ('preflight/rings.py','preflight/rings.txt','runs/geometry_audit.py',
                 'runs/regression.json','runs/clean.json','runs/geometry-first.json',
                 'runs/layout-first.json','preflight/DFM.pdf'):
        files[f"{REV}/{name}"] = read(ROOT / REV, name)
    for name in ("TASK.txt", "check_inputs.py"):
        files[name] = read(HERE, name)
    count = len(files)
    files["SHA256SUMS"] = "".join(f"{digest(files[k])}  {k}\n" for k in sorted(files)).encode()
    zip_name = STEM + ".zip"
    task_name = STEM + "-TASK.txt"
    with TemporaryDirectory(dir=HERE) as tmp:
        archive = Path(tmp) / zip_name
        unpack = Path(tmp) / "input"
        with ZipFile(archive, "w") as z:
            for name in sorted(files):
                z.writestr(ZipInfo(name), files[name], compress_type=ZIP_DEFLATED)
        with ZipFile(archive) as z:
            z.extractall(unpack)
        check(unpack)
        for folder in (REV, "RevF-R3.1"):
            subprocess.run([sys.executable, "-B", folder + "/retest/check_inputs.py"], cwd=unpack, check=True)
        check(unpack)
        summary = (f"唯一附件 {zip_name}，{archive.stat().st_size} 字节。\n"
                   f"ZIP SHA-256  {digest(archive.read_bytes())}\n"
                   f"清单含 {count} 个文件，另有清单自身。以下均为 SHA-256。\n")
        pins = ["SHA256SUMS", "TASK.txt", "check_inputs.py", f"{REV}/SHA256SUMS",
                EPRO, f"{REV}/hardware/{NAME}/pcb/PCB1.epcb2", GERBER]
        pins.extend(n for n in sorted(files) if n.startswith(f"{REV}/preflight/DFM") and n.endswith(".pdf"))
        summary += "".join(f"{k}  {digest(files[k])}\n" for k in pins)
        task = Path(tmp) / task_name
        task.write_bytes((summary + "\n").encode() + files["TASK.txt"])
        archive.replace(ROOT / "docs" / zip_name)
        task.replace(ROOT / "docs" / task_name)
        print(summary)


if __name__ == "__main__":
    main()
