"""Cross-check the archived packet, local EDA evidence and firmware against this checkout."""
import hashlib
import json
from pathlib import Path
import zipfile

if not __debug__:
    raise RuntimeError("Run without -O")
here = Path(__file__).resolve().parent
root = here.parents[2]
def load(name):
    return json.loads((here/name).read_bytes())
def sha(data):
    return hashlib.sha256(data).hexdigest()

hashes = load("hashes.json")
path = root/"docs/PowerTrace-RevF-R2-DeepSeek.zip"
assert sha(path.read_bytes()) == hashes["packet"]
run = load("run.json")
assert run["passed"] and run["closed"] and run["copyUnchanged"]
assert run["before"] == run["after"] and len(run["before"]) == 6
with zipfile.ZipFile(path) as packet:
    assert len(set(packet.namelist())) == len(packet.namelist()) == 268
    manifest = packet.read("SHA256SUMS")
    assert sha(manifest) == run["manifest"] == hashes["manifest"]
    entries = {}
    for row in manifest.decode("utf8").splitlines():
        digest, name = row.split("  ", 1)
        assert name not in entries and sha(packet.read(name)) == digest
        entries[name] = digest
        source = root / ("RevF-R2/retest/TASK.txt" if name == "TASK.txt" else name)
        assert source.resolve().is_relative_to(root), name
        current = source.read_bytes()
        if sha(current) != digest:
            # Some pre-existing Windows checkouts use CRLF in these text files.
            assert name.startswith(("RevC/", "studio/")) and source.suffix in (".h", ".c", ".s", ".py", ".txt"), name
            assert current.replace(b"\r\n", b"\n") == packet.read(name).replace(b"\r\n", b"\n"), name
    assert set(entries) == set(packet.namelist()) - {"SHA256SUMS"}
    prefix = "RevF-R2/hardware/PowerTrace-F-R2"
    assert entries[prefix+".epro"] == hashes["epro"]
    for item, digest in run["before"].items():
        assert entries[prefix+"/"+item] == digest
    for ext, digest in hashes["rebuilt"].items():
        assert entries["RevF-R2/Images/PowerTrace-R2."+ext] == digest
r = load("native-raw.json")["value"]
assert r["schematicCount"] == r["pcbCount"] == 55 and r["netCount"] == 40
assert len(r["pinMap"]) == 234 and not r["diff"]
assert all(a == b for ref, pin, a, b in r["pinMap"])
assert {x["page"]: x["scan"]["checkedCount"] for x in r["checks"]} == {"P1":31, "P2":24}
assert all(x["consistent"] and not x["diagnostics"] and not x["scan"]["overlaps"]
           and not x["scan"]["uncheckedComponents"] for x in r["checks"])
assert r["drc"]["state"] == "passed" and r["drc"]["totalCount"] == r["drc"]["failedItems"] == 0
assert r["ratlines"]["total"] == 0 and not r["ratlines"]["hasMore"]
commands = load("commands.json")
assert len(commands) == 8 and all(x["exitCode"] == 0 for x in commands)
print("R2 archive OK: 267 files, 234 pins, zero DRC and ratlines, matching BIN/HEX")
