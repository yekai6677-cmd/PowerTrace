"""Read archived evidence only. No EDA, compiler or third-party scripts are invoked."""
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

if not __debug__:
    raise SystemExit("Run without -O")
base = Path(__file__).resolve().parent
docs = base.parents[1]
replay = json.loads((base / "replay.json").read_bytes())


def digest(raw):
    return sha256(raw).hexdigest()


def archive(path, expected, prefix=""):
    assert digest(path.read_bytes()) == expected, path
    with ZipFile(path) as z:
        names = [n for n in z.namelist() if not n.endswith("/")]
        assert len(names) == len(set(names)) and all(n.startswith(prefix) for n in names)
        return {n.removeprefix(prefix): z.read(n) for n in names}


def manifest(raw):
    rows = raw.decode("utf-8-sig").replace("\r", "").splitlines()
    result = {line[66:]: line[:64] for line in rows}
    assert len(result) == len(rows)
    return result


def files(items, exclude=None):
    return {n: digest(blob) for n, blob in items.items() if n != exclude}


def read(raw):
    return raw.decode("utf-8-sig").replace("\r", "").strip()


def pair(side, tag, ih, rh, count, reversed_times, members):
    src = archive(docs / ("PowerTrace-RevF-R3" + tag + "-DeepSeek.zip"), ih,
                  "PowerTrace/" if not tag else "")
    dst = archive(base / side / "return.zip", rh,
                  "PowerTrace-RevF-R3-独立复测回传包/" if not tag else "")
    name = "SHA256SUMS" if tag else "SHA256SUMS.txt"
    assert len(dst) == members and manifest(dst[name]) == files(dst, name)
    report, = [blob for n, blob in dst.items() if n.endswith("REPORT.md") or n.endswith("报告.md")]
    body = "\n".join(line.rstrip() for line in read(report).splitlines())
    assert (base / side / "REPORT.md").read_text(encoding="utf-8").split("\n\n", 1)[1].strip() == body
    log = json.loads((base / side / "events.json").read_bytes())
    assert (log["inputSHA256"], log["returnSHA256"]) == (ih, rh)
    assert log["model"] == log["requestModelId"] == "deepseek-v4.1-flash"
    assert log["requestModelName"] == "DeepSeek-V4.1-Flash"
    calls = log["calls"]
    assert [c["seq"] for c in calls] == list(range(1, count+1))
    assert [c["seq"] for c in calls if c["finish"] < c["start"]] == reversed_times
    assert all(c["status"] == "completed" for c in calls)
    print(side, len(src), "input files,", len(dst), "returned files,", count, "host tool pairs")
    return src, dst


def compare(index, cmd, code, raw):
    item = replay["steps"][index]
    assert item["cmd"] == " ".join(cmd) and item["exit"] == code == item["expected"]
    output = read(raw).replace("<WORKSPACE>\\input\\R3Sync-independent-01",
                               "<WORK>\\R3Sync-independent-01")
    assert output == item["stdout"], index


hw, hr = pair("hardware", "",
              "f96e69e89079f9e3c28af0f9882ecf9c17166f062cb8267a07e0effbc5f2f7ba",
              "c9fedc96d3dd5e3ceaf1a55230e5d03cbbef81730741419897f400813953a2d9",
              98, [46, 48], 88)
assert len(hw) == 55 and json.loads(hr["out/zip_check.json"])["sha256"] == digest(
    (docs / "PowerTrace-RevF-R3-DeepSeek.zip").read_bytes())
assert files(hw) == manifest(hr["out/manifest-before.sha256"]) == manifest(hr["out/manifest-after.sha256"])
for i, code in enumerate([0, 0, 2, 0, 0, 2], 1):
    name = f"logs/cmd{i}"
    meta = json.loads(hr[name + ".meta"])
    assert meta["exit"] == code
    compare(i-1, meta["command"], code, hr[name + ".out"])

first = "native/R3-independent-01/"
second = "native/R3-independent-02/"
assert json.loads(hr["logs/native01.meta"])["exit"] == 1
assert not json.loads(hr[first+"run.json"])["passed"]
assert "session binding mismatch" in read(hr["logs/native01.err"])
assert json.loads(hr["logs/native02.meta"])["exit"] == 0
run = json.loads(hr[second+"run.json"])
assert run["passed"] and run["copyUnchanged"] and run["closed"]
assert run["manifest"] == digest(hw["RevF-R3/SHA256SUMS"])
project = "RevF-R3/hardware/PowerTrace-F-R3/"
assert run["before"] == run["after"] == {n[len(project):]: digest(b) for n,b in hw.items() if n.startswith(project)}
raw = json.loads(hr[second+"native-raw.json"])["value"]
assert raw["schematicCount"] == raw["pcbCount"] == 61 and raw["netCount"] == 42
assert len(raw["pinMap"]) == 246 and not raw["diff"] and all(p[2] == p[3] for p in raw["pinMap"])
assert sorted(p["scan"]["checkedCount"] for p in raw["checks"]) == [26, 35]
for page in raw["checks"]:
    assert page["consistent"] and not page["diagnostics"]
    assert not page["scan"]["overlaps"] and not page["scan"]["uncheckedComponents"]
assert raw["drc"]["state"] == "passed" and raw["drc"]["totalCount"] == raw["ratlines"]["total"] == 0
print("6 offline outputs, native failure and retry, 246 pin mappings, DRC and ratlines OK")

fw, fr = pair("firmware", "-Sync",
              "6484cb82d4a8dc36be1bfc6c5db8196adc26b1ed7ee6ac24c9fb36d36d45a178",
              "e03728f285a5b89d591431f94864537c8ba68606165117c85427dc7facc9ca26",
              131, [15, 19], 47)
assert len(fw) == 239 and manifest(fw["SHA256SUMS"]) == files(fw, "SHA256SUMS")
for n in ("input_hashes", "input_hashes_after"):
    check = json.loads(fr["evidence/" + n + ".json"])
    assert not check["gaps"] and check["manifest"]["entries"] == 238
    for filename, data in check["given"].items():
        assert digest(fw[filename]) == data["actual_sha256"] == data["given_sha256"]
for i in range(1, 8):
    name, = [n[:-10] for n in fr if n.startswith(f"evidence/step{i:02}_") and n.endswith(".meta.json")]
    meta = json.loads(fr[name+".meta.json"])
    assert meta["exit_code"] == 0 and not fr[name+".stderr.bin"]
    compare(i+5, meta["command"], 0, fr[name+".stdout.bin"])
checks = json.loads(fr["evidence/step06_tree_checks.json"])["app_checks"]
for name in ("U4/App/app.c", "U4/App/journal.h", "U7/App/app.c"):
    c = checks[name]
    assert digest(fw[c["submitted"]]) == c["generated_sha256"] == c["submitted_sha256"]
assert replay["generated"] == 197 and replay["identical"]
print("7 firmware outputs and 3 generated application files OK. No hardware measurements.")
