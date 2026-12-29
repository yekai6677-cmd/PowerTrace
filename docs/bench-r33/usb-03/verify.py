"""Replay the published R3.3 USB observations, offline. No serial port is opened."""
from datetime import datetime
import json
from pathlib import Path
import re

from query import PATTERNS

ROOT = Path(__file__).resolve().parent


def snapshot(tag):
    data = json.loads((ROOT / (tag + '.json')).read_text('utf-8-sig'))
    assert data['tag'] == tag
    return data, datetime.fromisoformat(data['time'])


def replay(tag, rounds):
    data, start = snapshot(tag)
    log = ROOT / (tag + '.txt')
    if not rounds:
        assert not log.exists()
        for suffix in ('', '-check'):
            snap, end = snapshot(tag + suffix)
            assert any(d['Problem'] == 43 and '设备描述符请求失败' in d['FriendlyName']
                       for d in snap['devices'])
            assert not any('CH340' in d['FriendlyName'] for d in snap['devices'])
        assert end > start
        print(tag, 'descriptor failure 43 x2, serial not attempted')
        return
    if tag == 'L2-A2':
        assert 'COM7' in data['ports'] and not data['devices']
        data, checked = snapshot(tag + '-check')
        assert checked > start
        start = checked
    lines = log.read_bytes().splitlines()
    assert len(lines) == 3 * rounds + 2
    stamps, records = zip(*(line.split(b' ', 1) for line in lines))
    times = [datetime.fromisoformat(t.decode()) for t in stamps]
    assert start <= times[0] and times == sorted(times)
    port = records[0].split()[0].decode()
    assert port in data['ports']
    assert any(d['Problem'] == 0 and f'CH340 ({port})' in d['FriendlyName']
               for d in data['devices'])
    assert records[0] == f'{port} 115200 8N1 rounds={rounds}'.encode()
    for cmd, row in zip('qys' * rounds, records[1:-1], strict=True):
        prefix, reply = row.split(b' -> ')
        assert prefix == cmd.encode() and re.fullmatch(PATTERNS[cmd], reply)
        fields = reply.split(b',')
        if cmd == 's':
            assert fields[5:7] == [b'0', b'1'] and fields[8] == b'0'
        elif cmd == 'q':
            assert fields[15:17] == [b'1', b'0']
    n = 3 * rounds
    assert records[-1] == f'PASS {n}/{n}'.encode()
    print(tag, port, f'{n}/{n}', round((times[-1]-times[0]).total_seconds(), 3), 's')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run without -O')
    trials = [('L1-A1', 0), ('L1-B1', 10), ('L1-A2', 0), ('L1-B2', 100),
              ('L2-A1', 10), ('L2-B1', 0), ('L2-B2', 0), ('L2-A2', 100)]
    for trial, count in trials:
        replay(trial, count)
    off, _ = snapshot("off")
    assert not off["devices"] and "COM7" not in off["ports"]
    print("off: no COM7 or matching USB devices")
    for trial, count in [('direct-L2-A1', 0), ('direct-L2-B1', 10),
                         ('direct-L2-A2', 0), ('direct-L2-B2', 100)]:
        replay(trial, count)
