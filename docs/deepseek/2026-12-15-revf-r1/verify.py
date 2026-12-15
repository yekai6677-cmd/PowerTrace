"""PowerTrace Rev F R1. Offline verification only. Python 3.10+."""
from pathlib import Path
from collections import Counter
import collections
import hashlib
import json
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
E = ROOT.parents[2] / "RevE/hardware/PowerTrace-E/pcb/PCB1.epcb2"
F = "RevF/hardware/PowerTrace-F/pcb/PCB1.epcb2"
ZIP = "935f85fa2ea3609bb3b334426de7ae024a807872fb50d1f38350f31c515c0706"
MANIFEST = "6b34f0bffd59b27be5fe4146c4f591c493506b555f1fb2c7d0ab0a5a43555869"
EPRO = "c2761d9d92f27e09c58303ce5c87d5be0bab793fa9f161b064b454b2082f4bf5"

def digest(data):
    return hashlib.sha256(data).hexdigest()

def load(path):
    return json.loads((ROOT / path).read_bytes())

def records(data):
    active = False
    out = {"LINE": {}, "VIA": {}}
    for line in data.decode("utf-8").splitlines():
        head, body = line.split("||", 1)
        h = json.loads(head)
        typ = h["type"]
        if typ == "DOCHEAD":
            active = json.loads(body.rstrip("|"))["docType"] == "PCB"
        if not active or typ not in out:
            continue
        if body.strip("|"):
            out[typ][h["id"]] = json.loads(body.rstrip("|"))
        else:
            out[typ].pop(h["id"], None)
    return out

def geom(typ, obj):
    fields = ("netName layerId startX startY endX endY width" if typ == "LINE"
              else "netName centerX centerY holeDiameter viaDiameter")
    return tuple(obj[field] for field in fields.split())

def compare(old, new):
    report = {}
    for kind in ("LINE", "VIA"):
        a, b = old[kind], new[kind]
        exact = {i for i in a if b.get(i) == a[i]}
        u, v = (Counter(geom(kind, r) for r in m.values()) for m in (a, b))
        available = collections.defaultdict(list)
        for i in sorted(b.keys() - exact):
            available[json.dumps(b[i], sort_keys=True)].append(i)
        pairs = []
        for i in sorted(a.keys() - exact):
            copies = available[json.dumps(a[i], sort_keys=True)]
            if copies:
                pairs.append(dict(old=i, new=copies.pop(), geometry=list(geom(kind, a[i]))))
        report[kind] = dict(E=len(a), F=len(b), sameIdBody=len(exact),
                            sameGeometry=sum((u & v).values()), removed=sum((u-v).values()),
                            added=sum((v-u).values()), sameBodyNewId=pairs)
    return report

def check_native(who):
    run = load(who + "/run.json")
    raw = load(who + "/native-raw.json")
    assert run["manifest"] == MANIFEST and raw["ok"]
    assert run["passed"] and run["closed"] and run["copyUnchanged"]
    assert len(run["before"]) == 6 and run["before"] == run["after"]
    record = raw["value"]
    assert [(q["page"], q["scan"]["checkedCount"]) for q in record["checks"]] == [("P1",34),("P2",24)]
    for q in record["checks"]:
        assert q["consistent"] and not q["diagnostics"]
        assert not q["scan"]["overlaps"] and not q["scan"]["uncheckedComponents"]
    pins = record["pinMap"]
    assert len(pins) == len({(x[0],x[1]) for x in pins}) == 244
    assert len({x[0] for x in pins}) == record["schematicCount"] == record["pcbCount"] == 58
    assert len({x[2] for x in pins if x[2]}) == record["netCount"] == 42
    assert not record["diff"] and all(x[2] == x[3] for x in pins)
    assert dict((x[1],x[2]) for x in pins if x[0] == "SW1") == dict(zip("12345678",
           ["EXT1","IN1","OUT","EXT2","IN2","OUT","",""]))
    drc = record["drc"]
    assert drc["state"] == "passed" and drc["totalCount"] == drc["failedItems"] == 0
    assert not drc["violations"] and all(g["count"] == 0 for g in drc["groups"])
    assert record["ratlines"] == {"items": [], "hasMore": False, "total": 0}
    checked = drc.pop("checkedAt")
    return run, record, checked

def main(archive=None):
    if not __debug__:
        raise SystemExit("Do not use -O")
    for row in (ROOT / "SHA256SUMS").read_text("utf8").splitlines():
        h, name = row.split("  ", 1)
        assert digest((ROOT / name).read_bytes()) == h, name
    a, av, ta = check_native("deepseek")
    b, bv, tb = check_native("codex")
    assert av == bv and ta != tb and a["before"] == b["before"]
    events = load("events.json")
    assert events["model"] == "deepseek-v4.1-flash"
    calls = events["calls"]
    assert [c["seq"] for c in calls] == list(range(1,112))
    assert [c["testExit"] for c in calls if "testExit" in c] == [0,0,0,0,0,1,0]
    assert calls[67]["command"].endswith("tests/ui.py")
    assert b"No module named 'tkinter'" in (ROOT / "deepseek/06-tests-ui.log").read_bytes()
    for name, h in load("original-sha256.json").items():
        if not name.startswith(("04-", "06-", "REPORT")):
            assert digest((ROOT / "deepseek" / name).read_bytes()) == h
    tests = load("codex/supplement.json")
    assert tests["zip"] == ZIP and tests["manifest"] == MANIFEST
    assert tests["before"] == tests["after"] == 255
    assert [t["exit"] for t in tests["tests"]] == [0]*5
    assert tests["tests"][3]["script"] == "RevF/tests/ui.py"
    print("PASS records | 111 actions | 2 native runs | 58 parts, 244 pads, 42 nets | DRC 0, ratlines 0")
    print("UI: WorkBuddy exit 1 (tkinter), Codex supplement exit 0")
    evidence = load("copper.json")
    line = evidence["LINE"]
    assert line["sameIdBody"] == 330 and len(line["sameBodyNewId"]) == 17
    assert line["sameGeometry"] == 347 and evidence["VIA"]["sameGeometry"] == 68
    assert evidence["fSha256"] == a["before"]["pcb/PCB1.epcb2"]
    if not archive:
        print("PCB source comparison skipped. Pass the R1 ZIP path for full offline replay.")
        return
    assert digest(Path(archive).read_bytes()) == ZIP
    assert digest(E.read_bytes()) == evidence["eSha256"]
    with zipfile.ZipFile(archive) as z:
        assert digest(z.read("SHA256SUMS")) == MANIFEST
        manifest = z.read("SHA256SUMS").decode().splitlines()
        assert len(manifest) == 255
        for row in manifest:
            h, name = row.split("  ", 1)
            assert digest(z.read(name)) == h, name
        assert digest(z.read("RevF/hardware/PowerTrace-F.epro")) == EPRO
        for n, h in a["before"].items():
            assert digest(z.read("RevF/hardware/PowerTrace-F/" + n)) == h
        old, new = records(E.read_bytes()), records(z.read(F))
        ref = json.loads(z.read("reference/RevE/real.json"))
        lock = json.loads(z.read("RevF/verification/PowerTrace-F/lock.json"))
        assert lock["commonLines"] == 330 and lock["commonVias"] == 68
        for kind, field, n in (("LINE","tracks",7),("VIA","vias",5)):
            assert Counter(geom(kind, o) for o in old[kind].values()) == Counter(tuple(x[:n]) for x in ref[field])
        result = compare(old, new)
        assert all(result[k] == evidence[k] for k in result)
    print("PASS ZIP + 255 files | tracks 330 same ID + 17 new IDs = 347 matching | 68 vias")

if __name__ == "__main__":
    main(*sys.argv[1:])
