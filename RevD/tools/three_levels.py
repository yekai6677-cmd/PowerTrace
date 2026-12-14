"""Rev D, J6 loopback. Fit high/CAL, then independently check HOLD in mV."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from RevC.tools.calibrate import convert, fit, level, read


def evaluate(cal, high, low, hold, middle):
    if not (low < middle < high):
        raise ValueError("表读数应满足 CAL < HOLD < 常态，统一用 mV")
    if cal.seq == hold.seq:
        raise ValueError("请在同一次上电中分别记录 J9 和 HOLD 两个事件")
    coeff = fit(cal, high, low)
    checks = []
    for i, (raw, c) in enumerate(zip(zip(*hold.rows), coeff), 1):
        baseline = level(raw[20:170])
        plateau = level(raw[300:900])
        if abs(baseline - c["high"]) > 80:
            raise ValueError(f"CH{i} 两次高档相差超过 80 mV，请复核供电并重测")
        if not (c["low"] < plateau < hold.limit < baseline):
            raise ValueError(f"CH{i} 缺少独立的 HOLD 平台，请断开 J9 并检查 J6 和门限")
        if min(plateau - c["low"], baseline - plateau) < 250:
            raise ValueError(f"CH{i} HOLD 与校准端点过近，请核对文件和跳帽")
        corrected = c["gain"] * plateau + c["offset_mV"]
        checks.append(dict(channel=i, raw_mV=plateau, corrected_mV=round(corrected, 2),
                           before_mV=round(plateau-middle, 2), after_mV=round(corrected-middle, 2)))
    return coeff, checks


def run(cal, high, low, hold, middle, event, output):
    if output.suffix.lower() != ".csv":
        raise ValueError("输出文件须为 .csv")
    report = output.with_suffix(".json")
    if output.exists() or report.exists():
        raise FileExistsError("请为结果和报告选一个新文件名")
    a, b, capture = (read(path) for path in (cal, hold, event))
    coeff, checks = evaluate(a, high, low, b, middle)
    result = convert(capture, coeff)
    result.write(output)
    info = dict(method="J6 dual loopback, high + J9, independent K4 HOLD",
                meter_mV=dict(high=high, J9=low, HOLD=middle), channels=coeff,
                independent_hold=checks, event_id=capture.seq, original_limit_mV=capture.limit,
                displayed_limit_mV=result.limit,
                extrapolated_points=[sum(not c["low"] <= r[i] <= c["high"] for r in capture.rows)
                                     for i, c in enumerate(coeff)],
                sha256={k:sha256(p.read_bytes()).hexdigest() for k,p in
                        [("cal",cal), ("hold",hold), ("event",event), ("output",output)]})
    with report.open("x", encoding="utf-8") as f:
        json.dump(info, f, indent=2)
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key, kind, note in [
        ("cal",Path,"接通 J9 的原始 UART CSV"), ("high",int,"常态 mV"), ("low",int,"J9 mV"),
        ("hold",Path,"断开 J9 后按 HOLD 的原始 UART CSV"), ("middle",int,"HOLD mV"),
        ("event",Path,"待校正的双路 UART CSV，可复用 HOLD 文件"), ("output",Path,"新 CSV 文件")]:
        parser.add_argument(key, type=kind, help=note)
    try:
        info = run(**vars(parser.parse_args()))
    except (OSError, ValueError, IndexError) as exc:
        parser.error(str(exc))
    for c, count in zip(info["independent_hold"], info["extrapolated_points"]):
        print(f"CH{c['channel']}  HOLD 相对表读数的偏差  修正前 {c['before_mV']:+.2f} mV  "
              f"修正后 {c['after_mV']:+.2f} mV  目标事件外推 {count} 点")
