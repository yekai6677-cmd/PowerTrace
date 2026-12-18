"""Synthetic meter and serial points. No physical measurements."""
import csv
import json
import tempfile
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from calibration import fit, coefficients_text

if not __debug__:
    raise SystemExit("Disable -O")

# Reference equals CH1 + 40 and CH2 + 70 for endpoint data.
rows = [
    ("3300", "DC,100,3260,8,3230,10"),
    ("5000", "DC,100,4960,8,4930,6"),
    ("4100", "DC,100,4070,8,4010,9"),
]
report = fit(rows)
a, b = report["channels"]
assert (a["gain"], a["offset_mV"], a["error_mV"]) == (1,40,10)
assert (b["gain"], b["offset_mV"], b["error_mV"]) == (1,70,-20)
assert "CH2" in coefficients_text(report) and "-20.0" in coefficients_text(report)
print("OK: two independent corrections and signed held-out residuals")
for bad in [
    [rows[1], rows[0], rows[2]],
    rows[:2] + [rows[0]],
    rows[:2] + [("4100", rows[0][1])],
    rows[:2] + [("4100", "DC,100,4070,81,4010,9")],
    rows[:2] + [("4100", "DC,100,4070,5,4010,200")],
    rows[:2] + [("4100", "DCWAIT,75")],
    rows[:2] + [("nan", rows[2][1])],
    rows[:2] + [("4.1", rows[2][1])],
]:
    try:
        fit(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(bad)
assert fit(rows, check=0)["channels"][0]["gain"] != 1
print("OK: unstable, missing, duplicate, reversed and invalid inputs rejected")

from calibration import export_wave, load_report, save_report
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "studio"))
from trace import Trace
trace = Trace(8, 4500, [(3260,3230)]*500 + [(4961,4930)]*500, "UART-CH1")
work = Path(__file__).resolve().parents[2] / "build/r2fw"
work.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(dir=work) as temp:
    path = Path(temp)/"data.json"
    save_report(path, report)
    data = json.loads(path.read_text(encoding="utf8"))
    assert data["points"][0]["meter_mV"] == 3300
    data["channels"][0]["gain"] = 9
    path.write_text(json.dumps(data), encoding="utf8")
    loaded = load_report(path)
    assert loaded["channels"] == report["channels"]
    path = Path(temp)/"cal.csv"
    export_wave(path, loaded, trace)
    with path.open(encoding="utf-8-sig", newline="") as fp:
        data = list(csv.DictReader(fp))
    assert len(data)==1000 and data[0]["ch1_raw_mV"] == "3260"
    assert float(data[0]["ch2_corrected_mV"]) == 3300
    assert data[500]["ch1_extrapolated"]=="1" and data[500]["ch2_extrapolated"]=="0"
    assert trace.rows[0] == (3260,3230)
    try:
        export_wave(path, loaded, trace)
        raise AssertionError("overwrote original")
    except FileExistsError:
        pass
print("OK: JSON reload, raw and corrected CSV, extrapolation and overwrite guard")
