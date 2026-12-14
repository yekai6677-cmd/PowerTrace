"""Verify the public extracts. With --replay, test historical code in temporary directories."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
C = HERE / "codex"
W = HERE / "workbuddy"
BASE = "dc95d854b8a62951708f0c333464d67dc49144f4"
OLD = "b5e58b1c1eea77b0f70ea71b85f8e42e33444fcb"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify():
    for line in (HERE / "SHA256SUMS").read_text("utf8").splitlines():
        expected, name = line.split("  ", 1)
        check(digest(HERE / name) == expected, name)
    log = load(W / "events.json")
    events = log["events"]
    check(log["git_head"] == OLD and log["model"] == "deepseek-v4.1-flash", "source")
    check([x["seq"] for x in events] == list(range(1, 61)), "sequence")
    for e in events:
        start, end = (datetime.fromisoformat(e[k]) for k in ("start", "end"))
        check(datetime.fromisoformat(log["user_message"]) <= min(start, end) and max(start, end) <=
              datetime.fromisoformat(log["final_message"]), e["seq"])
    check([x["seq"] for x in events if x["end"] < x["start"]] == [10, 14, 18, 23, 27, 31], "timestamp anomalies")
    check([x["tool_status"] for x in events].count("incomplete") == 1, "incomplete")
    outputs = {e["seq"]: e["output"] for e in events if "output" in e}
    check(outputs[39].count('"status": "ready"') == 3 and
          outputs[39].count('"status": "blocked"') == 2, "planning")
    check("spawnSync zig" in outputs[40] and "FileNotFoundError" in outputs[41]
          and "No module named 'tkinter'" in outputs[42], "failures")
    check(outputs[48].count("'ok': True") == outputs[48].count("REF_UNVERIFIABLE") == 6, "format")
    check("Ran 5 tests" in outputs[50] and "\nOK\n" in outputs[50], "calibration")
    plan = load(W / "plan.json")
    check(digest(W / "plan.json") == log["plan_sha256"], "plan hash")
    check(plan["wish"] == "记录窗口改成 1 秒" and plan["status"] == "ready"
          and plan["specs"]["window_ms"] == [20, 80], "window")
    old, new, third = [load(C / name) for name in ("baseline.json", "candidate.json", "case03.json")]
    check(old["reference"] == OLD and old["hal"] == new["base"] == third["base"] == BASE, "revision")
    check(new["patch_sha256"] == third["patch_sha256"] == digest(C / "guard.patch"), "patch")
    before, after = old["input_probes"], new["rerun"]
    check(len(before) == len(after) == 12, "probe count")
    for a, b in zip(before, after):
        check(a["wish"] == b["wish"] and b["planMatches"], "paired input")
    for a in before[:6]:
        check("=== " + a["wish"] + " ===\nstatus= " + a["status"] + " |" in outputs[51], a["wish"])
    for i in (1, 2, 3):
        check((C / f"0{i}.txt").read_text("utf8").strip() == before[8 + i]["wish"], i)
    check(third["before"] == third["after"] and len(third["before"]) == 5 and
          third["exit_code"] == 2 and third["stdout"]["status"] == "blocked" and
          third["stdout"]["wish"] == before[-1]["wish"] and not third["eda_output_folders"], "03")
    print("OK: hashes, 60 tool pairs, 6 shared probes, 12 paired tests, case 03")
    return before, after, plan


def replay(groups):
    before, after, plan = groups
    for ref, tests, patch in [(OLD, before, False), (BASE, after, True)]:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=HERE)
            names = git("ls-tree", "-r", "--name-only", "-z", ref, "--",
                        "agent", "hardware", "examples").decode("utf8").split("\0")
            for name in filter(None, names):
                path = root / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(git("show", ref + ":" + name))
            env = dict(os.environ, LCEDA_CLI=str(root / "DISABLED"), PYTHONDONTWRITEBYTECODE="1")
            env.pop("GIT_DIR", None)
            env.pop("GIT_WORK_TREE", None)
            if patch:
                subprocess.run(["git", "-c", "core.autocrlf=false", "apply", str(C / "guard.patch")],
                               cwd=root, env=env, check=True)
            for case in tests:
                result = subprocess.run([sys.executable, "agent/wish.py", case["wish"]], cwd=root,
                                        env=env, stdout=subprocess.PIPE, timeout=45)
                actual = json.loads(result.stdout)
                check((result.returncode, actual["status"]) == (case["returncode"], case["status"]),
                      case["wish"])
                saved = load(root / "build/plan.json")
                if patch:
                    check(saved["wish"] == case["wish"] and saved["status"] == case["status"]
                          and actual.get("reasons") == case.get("reasons"), case["wish"])
                else:
                    check(actual.get("specs", {}).get("adc_pins") == case["adc"] and
                          actual.get("specs", {}).get("window_ms") == case["window"], case["wish"])
                    if case["wish"] == plan["wish"]:
                        check(saved == plan, "WorkBuddy plan differs")
            print(ref[:7], "candidate" if patch else "original", "12/12 matched")
            if patch:
                subprocess.run([sys.executable, "tests/guard_test.py", "-v"], cwd=root, env=env,
                               check=True, timeout=120)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    verified = verify()
    if args.replay:
        replay(verified)
