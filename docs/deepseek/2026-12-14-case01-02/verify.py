"""Verify the 2026-12-14 archive offline. No EDA launch or writes."""
import hashlib
import json
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2] / "hardware/PowerTrace"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(name):
    return json.loads((HERE / name).read_bytes())


def check(ok, context):
    if not ok:
        raise ValueError(context)


def pcb(data):
    active = False
    types = {k: {} for k in ("COMPONENT", "POLY", "LINE", "VIA", "PAD_NET", "STRING")}
    designators = {}
    for line in data.decode("utf-8-sig").splitlines():
        if "||" not in line:
            continue
        h, value = line.split("||", 1)
        h = json.loads(h)
        kind = h["type"]
        if kind == "DOCHEAD":
            active = json.loads(value.rstrip("|"))["docType"] == "PCB"
        if not active or not value.rstrip("|"):
            continue
        obj = json.loads(value.rstrip("|"))
        if kind in types:
            check(h["id"] not in types[kind], "duplicate PCB identity")
            types[kind][h["id"]] = obj
        if kind == "ATTR" and obj.get("key") == "Designator":
            designators[obj["value"]] = obj["parentId"]
    return types, designators


def net(board, name, pin):
    rows, labels = board
    result, = [o["padNet"] for k, o in rows["PAD_NET"].items()
               if json.loads(k)[1:3] == [labels[name], str(pin)]]
    return result


def main():
    for line in (HERE / "SHA256SUMS").read_text("utf8").splitlines():
        expected, name = line.split("  ", 1)
        check(sha((HERE / name).read_bytes()) == expected, name)
    files = read("files.json")
    log = read("events.json")["events"]
    check([e["seq"] for e in log] == list(range(1, 18)), "events")
    check([e["job_status"] for e in log if "job_status" in e] ==
          ["completed", "failed", "completed"], "attempts")
    check("SERVER_SHUTTING_DOWN" in str(log[7]["stage_excerpt"]), "interruption")
    check(files["02"]["project"] == files["02"]["source_after"], "working copy")
    for path, expected in files["02"]["reference"].items():
        check(sha((BASE / path).read_bytes()) == expected, "historical reference " + path)
    base = pcb((BASE / "pcb/PCB1.epcb2").read_bytes())
    boards = {}
    for case, event, name, parts, pads in [
        ("01", log[3], "PowerTrace", 29, 143), ("02", log[10], "PowerTrace-B", 34, 154)
    ]:
        v = read(case + "/verification.json")
        check((v["board"], v["size_mm"], v["components"], v["pads"]) ==
              (name, [56, 40], parts, pads), case)
        check(v["schematic"] == v["overlaps"] == [] and v["drc"]["state"] == "passed"
              and v["drc"]["totalCount"] == v["ratlines"] == 0, "diagnostics")
        for f, digest in v["sha256"].items():
            check(sha((HERE / case / f).read_bytes()) == digest, f)
        with zipfile.ZipFile(HERE / case / "Gerber.zip") as z:
            check(z.testzip() is None, "Gerber CRC")
        with zipfile.ZipFile(HERE / case / "project.zip") as z:
            check({path.split("/", 1)[1]: sha(z.read(path)) for path in z.namelist()} ==
                  files[case]["project"], "project files")
            board = pcb(z.read(name + "/pcb/PCB1.epcb2"))
        boards[case] = board
        check(len(board[0]["COMPONENT"]) == parts and len(board[0]["PAD_NET"]) == pads, name)
        check(net(board, "U4", 11) == "AN1" and net(board, "U4", 12) ==
              ("" if case == "01" else "AN2"), "U4 connection")
        spec = event["plan"]["specs"]
        samples = spec["per_channel_Hz"] * sum(spec["window_ms"]) // 1000
        check(samples == 1000 and spec["flash_record_bytes"] == 32 + samples * int(case) * 2, "record")
        print(case, parts, "parts,", pads, "pads, DRC and ratlines zero")
    b = boards["02"]
    check(set(b[1]) - set(base[1]) == {"C10", "D3", "J5", "R9", "R10"}, "additions")
    for kind, original in base[0].items():
        new = b[0][kind]
        check(original.keys() <= new.keys(), kind)
        changed = [k for k in original if original[k] != new[k]]
        summary = dict(original=len(original), added=len(new) - len(original), changed=changed)
        check(summary == log[10]["locks"][kind], kind)
        if kind == "PAD_NET":
            key, = changed
            check(json.loads(key)[1:3] == [base[1]["U4"], "12"] and
                  net(base, "U4", 12) == "" and dict(original[key], padNet="AN2") == new[key],
                  "U4.12 delta")
        else:
            check(not changed, kind)
    print("Reference -> 02: existing geometry preserved, U4.12 -> AN2, 5 components added.")


if __name__ == "__main__":
    main()
