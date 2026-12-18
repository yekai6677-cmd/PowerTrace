"""PC-only linear correction of the two voltage channels, units in mV."""
import csv
import json
from datetime import datetime
from pathlib import Path

LEVELS = ("J9 低档", "K1 复位高档", "K4 保持档")
MAX_SPREAD = 80


def parse_dc(line):
    fields = line.strip().split(",")
    if len(fields) != 6 or fields[:2] != ["DC", "100"] or not all(x.isdecimal() for x in fields[2:]):
        raise ValueError("需要完整的 DC,100,均值1,极差1,均值2,极差2 记录")
    values = list(map(int, fields[2:]))
    if max(values) > 14190:
        raise ValueError("读数超出 ADC 范围")
    return values[::2], values[1::2]


def fit(rows, check=2):
    """Fit the two non-check rows. Never use the independent check to fit."""
    if len(rows) != 3 or check not in range(3):
        raise ValueError("需要三档独立读数")
    points = []
    for name, (reading, line) in zip(LEVELS, rows):
        try:
            meter = float(reading)
        except (TypeError, ValueError):
            raise ValueError(f"{name}请填写万用表读数，单位 mV") from None
        means, spreads = parse_dc(line)
        if max(spreads) > MAX_SPREAD:
            raise ValueError(f"{name}波动超过 {MAX_SPREAD} mV，请稳定后重读")
        if not 0 < meter <= 12000 or not all(0 < x <= 12000 for x in means):
            raise ValueError(f"{name}读数应在 0–12000 mV 内且非零")
        points.append(dict(level=name, meter_mV=meter, dc=line.strip(),
                           mean_mV=means, spread_mV=spreads))
    indexes = [i for i in (0, 2, 1) if i != check]
    low, high = (points[i] for i in indexes)
    third = points[check]
    channels = []
    for ch in range(2):
        x = [p["mean_mV"][ch] for p in points]
        y = [p["meter_mV"] for p in points]
        if not all(v[0] + 100 <= v[2] <= v[1] - 100 for v in (x, y)):
            raise ValueError("请核对三档，低档 < K4 < 高档，相邻档至少相差 100 mV，不能重复使用同一读数")
        x0, x1 = low["mean_mV"][ch], high["mean_mV"][ch]
        gain = (high["meter_mV"] - low["meter_mV"]) / (x1 - x0)
        offset = low["meter_mV"] - gain * x0
        corrected = gain * x[check] + offset
        channels.append(dict(gain=gain, offset_mV=offset, raw_range_mV=[x0, x1],
                             check_mV=corrected, error_mV=corrected-third["meter_mV"]))
    return dict(format="PowerTrace-R2-DC-1", created=datetime.now().astimezone().isoformat(),
                points=points, check=check, channels=channels)


def coefficients_text(report):
    lines = []
    for i, c in enumerate(report["channels"], 1):
        lines.append(f'CH{i}   校正值 = {c["gain"]:.6f} × 原值 {c["offset_mV"]:+.1f} mV'
                     f'    核验 {c["check_mV"]:.1f} mV    误差 {c["error_mV"]:+.1f} mV')
    return "\n".join(lines)


def save_report(path, report):
    with Path(path).open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2, ensure_ascii=False, allow_nan=False)


def load_report(path):
    """Recompute coefficients from saved meter and DC observations."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data["format"] != "PowerTrace-R2-DC-1" or type(data["check"]) is not int:
            raise ValueError("不支持的记录格式")
        rows = [(p["meter_mV"], p["dc"]) for p in data["points"]]
        return fit(rows, data["check"])
    except (KeyError, TypeError, AttributeError, OverflowError, ValueError) as exc:
        raise ValueError("无法加载校准记录，请核对原始三档读数") from exc


def export_wave(path, report, trace):
    trace.check()
    if len(trace.rows[0]) != 2 or trace.source not in ("UART", "UART-CH1", "UART-CH2"):
        raise ValueError("请先在主窗口选择这块板的双路串口波形或原始 CSV")
    with Path(path).open("x", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(["source", "id", "limit_raw_mV", "time_us", "ch1_raw_mV", "ch2_raw_mV",
                         "ch1_corrected_mV", "ch2_corrected_mV", "ch1_extrapolated", "ch2_extrapolated"])
        for i, row in enumerate(trace.rows):
            corrected, extrapolated = [], []
            for x, channel in zip(row, report["channels"]):
                corrected.append(round(x * channel["gain"] + channel["offset_mV"], 3))
                lo, hi = channel["raw_range_mV"]
                extrapolated.append(int(not lo <= x <= hi))
            writer.writerow([trace.source, trace.seq, trace.limit, (i-200)*100,
                             *row, *corrected, *extrapolated])
