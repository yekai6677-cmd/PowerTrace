"""Read only the submitted R3 snapshot. Units: Excellon mm, PCB mil."""
import io
import json
import math
from pathlib import Path
import re
from zipfile import ZipFile

docs = Path(__file__).resolve().parents[2]
prefix = "PowerTrace/RevF-R3/"
with ZipFile(docs / "PowerTrace-RevF-R3-DeepSeek.zip") as snapshot:
    gerber = snapshot.read(prefix + "fabrication/PowerTrace-F-R3/Gerber.zip")
    pcb = snapshot.read(prefix + "hardware/PowerTrace-F-R3/pcb/PCB1.epcb2")
    parts = json.loads(snapshot.read(prefix + "verification/PowerTrace-F-R3/pcb-readback.json"))["data"]


def holes(text, tool):
    """Return center x, y, drill diameter and total length for this export."""
    if "METRIC" not in text:
        raise ValueError("Expected metric Excellon")
    width = float(re.search(rf"^{tool}C([\d.]+)", text, re.M)[1])
    active = False
    for line in text.splitlines():
        if line.startswith("T"):
            active = line == tool
        if active and line.startswith("X"):
            points = re.fullmatch(r"X([\d.]+)Y([\d.]+)(?:G85X([\d.]+)Y([\d.]+))?", line)
            x, y, u, v = points.groups()
            a, b = (float(x), float(y)), (float(u or x), float(v or y))
            yield (a[0]+b[0])/2, (a[1]+b[1])/2, width, width+math.dist(a, b)


with ZipFile(io.BytesIO(gerber)) as fab:
    plated = fab.read("Drill_PTH_Through.DRL").decode()
    bare = fab.read("Drill_NPTH_Through.DRL").decode()
    outline = fab.read("Gerber_BoardOutlineLayer.GKO").decode()
if "G01X177800Y0D01*" not in outline or "%FSLAX45Y45*%" not in outline:
    raise ValueError("Check J1 edge datum")
j1 = sorted(holes(plated, "T02"), key=lambda h: h[1])
left, right = sorted(holes(bare, "T01"))
sw_a, sw_b = sorted(holes(plated, "T04"))
if len(j1) != 4:
    raise ValueError("Expected four J1 shell slots")
for label, slots, recommended in (("edge", j1[:2], 1.40), ("inner", j1[2:], 1.70)):
    for x, y, width, length in slots:
        print(f"J1 {label} ({x:.3f},{y:.3f}) {width:.3f} x {length:.3f} mm, "
              f"length vs HRO {length-recommended:+.3f} mm")
print(f"J1 posts pitch {right[0]-left[0]:.3f} mm, Y from edge {left[1]:.3f} mm, "
      f"vs HRO {left[1]-5.79:+.3f} mm")
print(f"SW1 slots {sw_a[2]:.3f} x {sw_a[3]:.3f} mm, pitch {sw_b[0]-sw_a[0]:.3f} mm")


def pad(ref, num, shape):
    p, = [p for p in parts[ref]["pads"] if p[0] == num]
    if p[4][0] != shape or p[5] % 180 or (shape == "ELLIPSE" and p[4][1] != p[4][2]):
        raise ValueError("Check pad geometry")
    return p[2], p[3], p[4][1]/2, p[4][2]/2


tp, = [json.loads(line.split(b"||")[1].rstrip(b"|")) for line in pcb.splitlines() if b'"num":"TP8"' in line]
x, y, radius, _ = pad("J2", "4", "ELLIPSE")
gap = math.hypot(x-tp["centerX"], y-tp["centerY"]) - radius - tp["defaultPad"]["width"]/2
print(f'TP8 ({tp["netName"]}) to J2.4 copper {gap:.2f} mil = {gap*0.0254:.4f} mm')
x, y, radius, _ = pad("J8", "4", "ELLIPSE")
cx, cy, w, h = pad("C16", "2", "RECT")
dx, dy = max(abs(cx-x)-w, 0), max(abs(cy-y)-h, 0)
print(f"C16.2 to J8.4 copper {math.hypot(dx,dy)-radius:.2f} mil, "
      f"box gap {math.hypot(max(dx-radius,0),max(dy-radius,0)):.2f} mil")
