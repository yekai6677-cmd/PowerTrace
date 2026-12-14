"""Two-point correction of dual-channel Studio CSVs with a held FaultBox event."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from studio.trace import Trace

HEADER = ['source', 'id', 'limit_mV', 'time_us', 'ch1_mV', 'ch2_mV']


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        if next(csv.reader(f), []) != HEADER:
            raise ValueError('需要 Studio 双通道原始 CSV，电压单位 mV')
    t = Trace.read(path)
    if t.source != 'UART':
        raise ValueError('只接受 UART 原始记录，请勿使用模拟或已校准的 CSV')
    return t


def level(samples):
    if max(samples) - min(samples) > 80:
        raise ValueError('校准段波动超过 80 mV，请检查共地和接线，并长按 HOLD')
    return median(samples)


def fit(t, high, low):
    if not (0 <= low < high <= 12000 and high - low >= 500):
        raise ValueError('请按高、低顺序输入万用表读数，单位 mV，跨度至少 500 mV')
    result = []
    for i, values in enumerate(zip(*t.rows), 1):
        upper, lower = level(values[20:170]), level(values[300:900])
        if upper - lower < 400 or not (lower < t.limit < upper):
            raise ValueError(f'CH{i} 未记录到完整的高低两档，请把两个输入并接 OUT')
        gain = (high - low) / (upper - lower)
        if not 0.90 <= gain <= 1.10 or max(abs(upper-high), abs(lower-low)) > 250:
            raise ValueError(f'CH{i} 标定数据偏离过大，请复核读数、接线与供电')
        result.append(dict(gain=gain, offset_mV=low-gain*lower, high=upper, low=lower))
    return result


def convert(t, coeff):
    def adjust(value, ch):
        c = coeff[ch]
        return round(c['gain'] * value + c['offset_mV'])
    rows = [tuple(adjust(x, i) for i, x in enumerate(r)) for r in t.rows]
    new = Trace(t.seq, adjust(t.limit, 0), rows, 'UART_CAL')
    try:
        return new.check()
    except ValueError as exc:
        raise ValueError('换算后数据超出 Studio 表示范围，请保留原始记录') from exc


def run(reference, high, low, capture, output):
    report = output.with_suffix('.json')
    if output.suffix.lower() != '.csv':
        raise ValueError('输出文件应以 .csv 结尾')
    if output.exists() or report.exists():
        raise FileExistsError('输出或同名 JSON 已存在，请用新文件名')
    cal, event = read(reference), read(capture)
    co = fit(cal, high, low)
    result = convert(event, co)
    outside = [sum(not c['low'] <= r[i] <= c['high'] for r in event.rows)
               for i, c in enumerate(co)]
    result.write(output)
    metadata = dict(method='FaultBox HOLD', reference_mV=[high, low], channels=co,
                    event_id=event.seq, original_limit_mV=event.limit,
                    displayed_limit_mV=result.limit, extrapolated_points=outside,
                    sha256={k: hashlib.sha256(p.read_bytes()).hexdigest()
                            for k, p in [('reference', reference), ('event', capture), ('output', output)]})
    with report.open('x', encoding='utf-8') as f:
        json.dump(metadata, f, indent=2)
    return metadata


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path, help='两路共接的 HOLD 原始 CSV')
    parser.add_argument('high', type=int, help='常态万用表读数 mV')
    parser.add_argument('low', type=int, help='保持态万用表读数 mV')
    parser.add_argument('capture', type=Path, help='同一主机待修正的 UART CSV')
    parser.add_argument('output', type=Path, help='新 CSV 路径')
    args = parser.parse_args()
    try:
        info = run(**vars(args))
    except (OSError, ValueError, IndexError, csv.Error) as exc:
        parser.error(str(exc))
    for i, c in enumerate(info['channels']):
        print(f"CH{i+1}  增益 {c['gain']:.6f}  偏置 {c['offset_mV']:+.2f} mV  "
              f"超出标定区间 {info['extrapolated_points'][i]} 点")
    print('仅作离线校正，超出高低两档区间的数值为外推。')
