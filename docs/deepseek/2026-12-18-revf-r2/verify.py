"""Compare two archived Rev F R2 runs and recompute nominal OUT, offline."""
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

if not __debug__:
    raise SystemExit("Run without -O")
here = Path(__file__).resolve().parent
root = here.parents[2]
local = root / "docs/retest/2026-12-18-revf-r2"
r2 = root / "RevF-R2"


def load(path):
    return json.loads(path.read_bytes())


# Verify the exact public input and both rebuilt firmware images.
subprocess.run([sys.executable, "-B", str(local / "verify.py")], check=True)
receipt = load(local / "hashes.json")
archive = here / "return.zip"
assert hashlib.sha256(archive.read_bytes()).hexdigest() == "55585b5a60d5af60ed5c2a7b2e0ffb8eddd729206974d8d15ddde40732da983f"
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None and len(z.infolist()) == 13
    files = {Path(name).name: z.read(name) for name in z.namelist()}
    assert len(files) == 13
    for name in ("run.json", "native-raw.json", "REPORT.md"):
        entry = "PowerTrace-RevF-R2-独立复测报告.md" if name == "REPORT.md" else name
        assert (here / name).read_bytes() == files[entry]
report = (here / "REPORT.md").read_text(encoding="utf-8-sig")
assert all(receipt[key] in report for key in ("packet", "manifest", "epro"))
logs = {k: v.decode("utf8").replace("\r", "") for k, v in files.items() if k.endswith(".log")}
assert len(logs) == 9
for name in ["cmd%d.log" % n for n in range(1, 9)] + ["cmd6-retry.log"]:
    code = 1 if name == "cmd6.log" else 0
    # The first two commands have stdout only. Exit codes are in README.txt.
    assert re.search(r"(?m)^" + re.escape(name) + r"\s+[^\n]*exit=" + str(code) + r"\b",
                     files["README.txt"].decode("utf8"))
    if name not in ("cmd1.log", "cmd2.log"):
        assert logs[name].strip().endswith("exit=" + str(code))
assert all("SHA256 OK: 267 files; epro " + receipt["epro"] in logs[name]
           for name in ("cmd1.log", "cmd8.log"))
assert "55 components, 234 pads" in logs["cmd2.log"]
assert "independent copy unchanged, session closed" in logs["cmd3.log"]
assert "50 alternating synthetic events (no timing model)" in logs["cmd4.log"]
assert "signed held-out residuals" in logs["cmd5.log"]
assert "No module named 'tkinter'" in logs["cmd6.log"]
assert "OK: R2 controls" in logs["cmd6-retry.log"]
assert "PowerTraceC.uvprojx" in logs["cmd7.log"]

events = load(here / "events.json")
calls = events["calls"]
assert events["model"] == events["requestModelId"] == "deepseek-v4.1-flash"
assert [e["seq"] for e in calls] == list(range(1, 101))
assert all(events["request"] <= e["start"] <= e["finish"] <= events["answer"] for e in calls)
assert [e["seq"] for e in calls if e.get("shellExit")] == [16, 26, 30, 53, 75]

before = load(local / "run.json")
after = load(here / "run.json")
assert after["passed"] and after["closed"] and after["copyUnchanged"]
assert after["manifest"] == receipt["manifest"]
assert after["before"] == after["after"] == before["before"]
assert before["finish"] < after["start"] < after["finish"]
assert events["request"] < after["start"] < after["finish"] < events["answer"]
a, b = [load(folder / "native-raw.json") for folder in (local, here)]
assert a["ok"] and b["ok"]
assert a["value"]["drc"].pop("checkedAt") != b["value"]["drc"].pop("checkedAt")
assert a["value"] == b["value"]
pins = {(ref, pin): net for ref, pin, net, _ in b["value"]["pinMap"]}
old = load(root / "RevF/verification/PowerTrace-F/pad-diff.json")
prior = {(r, n): net for r, n, net, *_ in old["rows"]}
changed = {k for k in pins if pins[k] != prior[k]}
assert changed == {(r, str(i)) for r in ("J2", "J8") for i in range(1, 5)} | {("U4","45"), ("U4","46")}
assert len(prior) == 244 and len(pins) == 234
print("DeepSeek R2: 7 first-pass + Tk retry, 100 tool calls, matching EDA results, 10 changed pin nets")

# Both 43 kOhm paths load OUT when SW1 connects 2-3 and 5-6.
assert [pins["SW1", i] for i in "2356"] == ["IN1", "OUT", "IN2", "OUT"]
with (r2 / "BOM.csv").open(encoding="utf-8-sig") as f:
    parts = {r["位号"]: r["参数"] for r in csv.DictReader(f)}


def ohms(ref, net1, net2):
    assert (pins[ref, "1"], pins[ref, "2"]) == (net1, net2)
    value, unit = re.search(r"阻值:(\d+)(k?)Ω", parts[ref]).groups()
    return int(value) * (1000 if unit else 1)


ra = ohms("R7", "IN1", "AN1") + ohms("R8", "AN1", "GND")
rb = ohms("R9", "IN2", "AN2") + ohms("R10", "AN2", "GND")
feed = ohms("R13", "VBUS", "OUT")
loads = (None, ohms("R14", "OUT", "DA"), ohms("R15", "OUT", "DB"))
levels = [5 / (1 + feed * (1/ra + 1/rb + (1/r if r else 0))) for r in loads]
assert [round(v, 3) for v in levels] == [4.977, 4.164, 3.323]
print("OUT at ideal 5 V (calculated):", " / ".join(f"{v:.3f} V" for v in levels))
