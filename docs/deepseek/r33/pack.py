"""Build a standalone R3.3 review packet. No Git, network or EDA operations."""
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
REV = "RevF-R3.3"
NAME = "PowerTrace-F-R3.3"
STEM = "PowerTrace-RevF-R3.3-DeepSeek"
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
    # jsPDF embeds compressed image data. Scan its printable runs for text identifiers.
    scan = b"\n".join(re.findall(rb"[ -~]{8,}", data)) if name.endswith(".pdf") else data
    if PRIVATE.search(scan):
        raise ValueError(f"check private data: {name}")
    if name.endswith((".zip", ".epro")):
        with ZipFile(BytesIO(data)) as archive:
            for entry in archive.infolist():
                if PRIVATE.search(entry.filename.encode()) or PRIVATE.search(archive.read(entry)):
                    raise ValueError(f"check private data inside {name}")
    return data


def main():
    files = {}
    for folder in (REV, "RevF-R3.2"):
        base = ROOT / folder
        paths = [line.split("  ",1)[1] for line in read(base,"SHA256SUMS").decode().splitlines()]
        paths.extend(["SHA256SUMS","BOM.csv","README.md","DESIGN.md","CHECKLIST.md",
                      "runs/native-raw.json","runs/run.json","preflight/DFM.pdf",
                      "preflight/README.md","preflight/fit.md","retest/check_inputs.py"])
        if folder == REV:
            paths.extend(["tools/verify.py","tools/mechanical.py","tools/export.js","tools/patch.py",
                          "preflight/rings.py","preflight/rings.txt","preflight/check_fit.py",
                          "preflight/fit-results.json","retest/native.js","retest/run_native.py",
                          "fit-A4.pdf","runs/README.md","runs/verify.txt","runs/mask_audit.py",
                          "runs/geometry_audit.py","runs/mask_audit.txt","runs/geometry_audit.txt"])
        else:
            paths.extend(["preflight/CAM.md","preflight/purchase.md","preflight/dfm-review/pairs.csv",
                          "preflight/dfm-review/README.md","preflight/dfm-review/client.csv","meter.html"])
        for path in paths:
            files[folder+"/"+path] = read(base,path)
    files["RevF-R3/BENCH.md"] = read(ROOT,"RevF-R3/BENCH.md")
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
        for folder in (REV, "RevF-R3.2"):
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
