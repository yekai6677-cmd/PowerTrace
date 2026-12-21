"""只读校验公开复测证据。可选参数为原始完整回传包路径。不执行回传脚本。"""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
INPUT = HERE.parents[1] / "PowerTrace-RevF-R3.2-DeepSeek.zip"
RETURN = "c1db4edb360f6c27ea6aa3b092b359d2d7e761c181b09741fdd551818d25344b"
if not __debug__:
    raise SystemExit("禁止使用 -O，校验依赖 assert")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def table(data):
    lines = data.decode("utf-8-sig").splitlines()
    result = {}
    for line in lines:
        sha, name = line.split("  ", 1)
        assert name not in result and len(sha) == 64, name
        result[name] = sha
    return result


source = (HERE / "source-SHA256SUMS").read_bytes()
assert digest(source) == "5df78dee18113e8163f5eae9882dd7a45ab6cc1853f414e0334bced519cd5f1c"
expected = table(source)
assert len(expected) == 115
if len(sys.argv) == 2:
    original = Path(sys.argv[1])
    assert digest(original.read_bytes()) == RETURN
    with ZipFile(original) as archive:
        assert len(archive.namelist()) == 116
        for path in archive.namelist():
            name = path.split("/", 1)[1]
            if name == "SHA256SUMS":
                assert archive.read(path) == source
            else:
                assert digest(archive.read(path)) == expected[name], name
    print("PASS original 115 + manifest")

with ZipFile(HERE / "evidence.zip") as archive:
    files = {name: archive.read(name) for name in archive.namelist()}
    assert len(files) == len(archive.namelist()) == 64
for name, data in files.items():
    assert digest(data) == expected[name], name

commands = [p for p in files if p.endswith(".meta.json")]
assert len(commands) == 19
for path in commands:
    meta = json.loads(files[path])
    prefix = "logs/" + meta["name"]
    assert path == prefix + ".meta.json" and meta["exit_code"] == 0, path
    for stream in ("stdout", "stderr"):
        assert len(files[f"{prefix}.{stream}.bin"]) == meta[stream + "_bytes"], path

run = json.loads(files["native-01/run.json"])
assert all(run[k] is True for k in ("passed", "closed", "copyUnchanged"))
assert run["before"] == run["after"] and len(run["before"]) == 6
assert json.loads(files["native-01/close.json"])["value"]["status"] == "closed"
with ZipFile(INPUT) as bundle:
    manifest = bundle.read("SHA256SUMS")
    items = table(manifest)
    assert len(items) == 159 and len(bundle.namelist()) == 160
    for name, value in items.items():
        assert digest(bundle.read(name)) == value, name
    pins = files["hashes/input_hashes.txt"].decode("utf-8-sig").splitlines()
    assert digest(INPUT.read_bytes()) + "  <INPUT_ZIP> " + INPUT.name in pins
    critical = [line.split("  input/", 1) for line in pins if "  input/" in line]
    assert len(critical) == 9
    for value, name in critical:
        assert digest(bundle.read(name)) == value, name
    assert items["RevF-R3.2/SHA256SUMS"] == run["manifest"]
    for name, value in run["before"].items():
        assert items["RevF-R3.2/hardware/PowerTrace-F-R3.2/" + name] == value
    for step in ("step01_input_check", "step16_input_recheck"):
        assert digest(manifest).encode() in files[f"logs/{step}.stdout.bin"]
    for step in ("step02_r32_internal_check", "step17_r32_recheck"):
        assert items["RevF-R3.2/hardware/PowerTrace-F-R3.2.epro"].encode() in files[f"logs/{step}.stdout.bin"]

raw = json.loads(files["native-01/native-raw.json"])
v = raw["value"]
local = HERE.parents[2] / "RevF-R3.2/runs/native-raw.json"
baseline = json.loads(local.read_bytes())["value"]
for key in ("checks", "pinMap", "diff", "netCount", "pcbCount", "schematicCount", "ratlines"):
    assert v[key] == baseline[key], key
assert raw["ok"] and v["schematicCount"] == v["pcbCount"] == 61
assert len(v["pinMap"]) == 246 and not v["diff"] and v["netCount"] == 42
assert v["drc"]["state"] == "passed" and v["drc"]["totalCount"] == v["ratlines"]["total"] == 0
print("PASS input 159, evidence 64, commands 19, copy 6, components 61, pins 246, nets 42, DRC/ratlines 0")
