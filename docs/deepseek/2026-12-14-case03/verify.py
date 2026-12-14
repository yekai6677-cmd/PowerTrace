"""Read-only evidence check for this specific single-channel PowerTrace schematic."""
from pathlib import Path
from hashlib import sha256
import json
import sys

HERE = Path(__file__).resolve().parent
PAGE = "sch/Schematic1/P1.esch2"


def check(ok, name):
    if not ok:
        raise ValueError(name)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inspect(folder):
    records = []
    for line in (folder / PAGE).read_text("utf8").splitlines():
        if "||" in line:
            head, body = line.split("||", 1)
            body = body.rstrip("|")
            if head.startswith("{") and body.startswith("{"):
                h = json.loads(head)
                records.append((h.get("type"), h.get("id"), json.loads(body)))
    owner, = [b["parentId"] for t, _, b in records if t == "ATTR" and
              b.get("key") == "Designator" and b.get("value") == "U4"]
    comp, = [b for t, i, b in records if t == "COMPONENT" and i == owner]
    part = comp["partId"]
    check(part == "STM32G030C8T6.1" and comp["rotation"] == 0 and not comp["isMirror"], "U4")
    # Local pin IDs can repeat in different parts. Keep attributes within U4's symbol.
    attrs = {(b.get("parentId"), b["key"]): b.get("value") for t, _, b in records
             if t == "ATTR" and b.get("partId") == part}
    pins = []
    for t, i, b in records:
        if t != "PIN" or b.get("partId") != part:
            continue
        pins.append(dict(number=str(attrs[i, "Pin Number"]), name=attrs[i, "Pin Name"],
                         x=comp["x"] + b["x"], y=comp["y"] + b["y"]))
    check(len(set(p["number"] for p in pins)) == len(pins) == 48, "pin number uniqueness")
    by_number = [p for p in pins if p["number"] == "12"]
    by_name = [p for p in pins if p["name"] == "PA1"]
    check(by_number == by_name == [dict(number="12", name="PA1", x=720, y=650)], "pin mapping")
    return dict(symbol=part, pin_count=len(pins), pin=by_number[0])


def verify():
    for line in (HERE / "SHA256SUMS").read_text("utf8").splitlines():
        expected, name = line.split("  ", 1)
        check(digest(HERE / name) == expected, name)
    log = json.loads((HERE / "events.json").read_bytes())
    case = HERE / "03.txt"
    check(digest(case) == log["case_file_sha256"], "task file")
    check(case.read_text("utf8").strip() == log["query"] and
          sha256(log["query"].encode()).hexdigest() == log["query_sha256"], "prompt")
    events = log["events"]
    check([e["seq"] for e in events] == list(range(1, 33)), "sequence")
    check([e["seq"] for e in events if "code" in e] == [12, 30, 31], "invoke calls")
    check("PARAM_REQUIRED" in events[29]["result"]["error"]["message"], "retry")
    result = events[30]["result"]
    value = result["value"]
    check(result["ok"] and value["pinCount"] == 48 and events[30]["preview_designator"] == "U4", "U4")
    pin, = json.loads(value["pin12"])
    check([pin] == json.loads(value["pa1"]), "same pin")
    check([pin[k] for k in ("pinNumber", "pinName", "x", "y")] == ["12", "PA1", 720, 650], "PA1")
    audit = json.loads((HERE / "comparison.json").read_bytes())
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[2] / "hardware/PowerTrace"
    for path, expected in audit["standard_sha256"].items():
        check(digest(folder / path) == expected, path)
    check(inspect(folder) == audit["standard_mapping"] == audit["editor_mapping"], "mapping")
    print("OK: prompt, 32 tool pairs, retry, U4.12 = PA1, 5 standard files.")
    print("Editor mapping from archived data. No pre/post editor hashes available.")


if __name__ == "__main__":
    verify()
