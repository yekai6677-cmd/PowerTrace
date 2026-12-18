"""Offline integrity check for the 2026-12-18 R2.1 handoff. No code is run from the ZIP."""
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

here = Path(__file__).resolve().parent
root = here.parents[2]


def check(condition, name):
    if not condition:
        raise ValueError("Mismatch: " + name)


def digest(data):
    return sha256(data).hexdigest()


def load(name):
    return json.loads((here / name).read_text(encoding="utf-8"))


record = load("hashes.json")
packet = root / "docs" / record["zip"]
check(packet.stat().st_size == record["bytes"], "packet length")
check(digest(packet.read_bytes()) == record["sha256"], "packet SHA-256")
with ZipFile(packet) as z:
    names = z.namelist()
    manifest = z.read("SHA256SUMS").decode("utf-8").splitlines()
    check(len(manifest) == record["manifestEntries"] == 289, "manifest count")
    listed = []
    for line in manifest:
        expected, name = line.split("  ", 1)
        listed.append(name)
        data = z.read(name)
        check(digest(data) == expected, name)
        if name.startswith("RevF-R2.1/"):
            check(data == (root / name).read_bytes(), "published source " + name)
    check(sorted(names) == sorted(listed + ["SHA256SUMS"]), "ZIP contents")
    check(len(set(names)) == len(names), "duplicate names")
    for name, expected in record["entries"].items():
        check(digest(z.read(name)) == expected, name)
    task = z.read("TASK.txt")
    check(task == z.read("RevF-R2.1/retest/TASK.txt"), "root task")
    commands = re.findall(r"^\d+\. (python .+)$", task.decode("utf-8"), re.M)
    check(len(commands) == 8, "task commands")

for name, expected in record["logs"].items():
    check(digest((here / name).read_bytes()) == expected, name)
for label, expected in [("packet-run", commands), ("public-run", [commands[i] for i in (1, 3, 4, 5)])]:
    rows = load(label + ".json")
    check([row["command"] for row in rows] == expected, label + " command order")
    check(all(row["exitCode"] == 0 for row in rows), label + " exit codes")
    output = (here / (label + ".txt")).read_text(encoding="utf-8")
    for row in rows:
        check(row["started"] + "  " + row["command"] + "  exit=0" in output, label)
print("OK: 289 files, R2.1 source, archived packet 8/8 and public clone 4/4")
