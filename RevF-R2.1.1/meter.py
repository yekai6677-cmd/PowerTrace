"""R2.1.1 steady-state acceptance and serial protocol, all voltages in mV."""
from pathlib import Path
import sys
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'RevF-R2'))
from calibration import fit


def assess(rows):
    report = fit(rows, check=2)
    report['tolerance_mV'] = 100
    report['passed'] = all(abs(c['error_mV']) <= 100 for c in report['channels'])
    return report


def threshold(rows, target):
    report = assess(rows)
    if not report['passed']:
        raise ValueError('K4 独立核验未通过，禁止下发')
    low, high, _ = report['points']
    if not target.isascii() or not target.isdecimal() or len(target) > 5:
        raise ValueError('目标请填整数 mV')
    if not low['meter_mV'] < int(target) < high['meter_mV']:
        raise ValueError('目标必须严格位于 J9 与 K1 表值之间')
    raw = tuple(round((int(target)-c['offset_mV']) / c['gain']) for c in report['channels'])
    if not all(100 <= v <= 11900 for v in raw):
        raise ValueError('反算结果超出板端范围 100–11900 mV')
    for ch, (limit, k1) in enumerate(zip(raw, high['mean_mV']), 1):
        if limit + 60 > k1:
            raise ValueError(f'CH{ch} K1 均值 {k1} mV 距门限 {limit} mV 不足 60 mV，请降低目标')
    return raw


class Snapshot(NamedTuple):
    text: str
    post: int
    limits: tuple[int, int]


def parse_snapshot(line):
    f = line.strip().split(',')
    if len(f) != 19 or f[0] != 'R21' or f[6] not in ('b', 'd', 'l'):
        raise ValueError('状态格式错误')
    values = f[1:6] + f[7:]
    if not all(v.isascii() and v.isdecimal() and int(v) <= 0xffffffff for v in values):
        raise ValueError('状态数值错误')
    (mask, armed, post, a, b, scan, hit, miss, erase, last, peak, overruns,
     seq, storage, tx, erase_ms, scan_err) = map(int, values)
    if not (1 <= mask <= 3 and armed <= 3 and post <= 3 and scan <= 4096
            and 100 <= a <= 11900 and 100 <= b <= 11900 and storage <= 1):
        raise ValueError('状态数值越界')
    if (armed | post) & ~mask or armed & post:
        raise ValueError('快照通道位图矛盾')
    channels = ['无', 'CH1', 'CH2', '双路']
    mode = {'b': '连发', 'd': '摘要', 'l': '整帧'}[f[6]]
    flash = '可用' if storage else '不可用'
    text = (f'快照  #{seq}   {mode}   已选 {channels[mask]}   布防 {channels[armed]}   后窗 {channels[post]}'
            f'   门限 CH1 / CH2  {a} / {b} mV   Flash {flash}\n'
            f'预读 {scan} B   命中 {hit}   未命中 {miss}   空槽检查读错 {scan_err}   擦除 {erase} 次   上次事件擦除 {erase_ms} ms\n'
            f'事件停采 {last} ms   最长 {peak} ms   采集异常 {overruns}   发送异常 {tx}')
    return Snapshot(text, post, (a, b))


def snapshot(line):
    return parse_snapshot(line).text


def command(a, b):
    data = a.to_bytes(2, 'big') + b.to_bytes(2, 'big')
    check = data[0] ^ data[1] ^ data[2] ^ data[3]
    return '!' + ''.join(chr(65 + nibble) for v in (*data, check)
                         for nibble in (v >> 4, v & 15)) + '\n'
