"""Exercise the visible wizard and wire protocol with synthetic serial input."""
from pathlib import Path
import sys
import tkinter as tk
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio_f import Candidate
if not __debug__:
    raise SystemExit('Disable -O')


class Port:
    def __init__(self, *chunks):
        self.chunks = iter(chunks)
        self.is_open = True
        self.sent = []

    def read_until(self, sep, size):
        chunk = next(self.chunks, b'')
        self.is_open = bool(chunk)
        return chunk

    def write(self, data):
        self.sent.append(data)
        return len(data)

    def close(self):
        self.is_open = False


def reply(*chunks):
    ui.reader(Port(*chunks), ui.session)
    ui.poll()


root = tk.Tk()
root.withdraw()
ui = Candidate(root)
ui.link = Port()
snapshot = b'R21,3,2,1,4460,4430,b,128,23,4,10,32,74,0,9,1,0,24,1\n'
ui.query()
assert ui.link.sent == [b'q']
reply(snapshot[:10], snapshot[10:])
for word in ('已选 双路', '布防 CH2', '后窗 CH1', '4460 / 4430', '128', '23', '74', '24'):
    assert word in ui.snapshot.get(), ui.snapshot.get()
reply(b'BUSY\n')
assert '后窗' in ui.status['text']
for invalid in (b'R21,1,2,0,', b'R21,3,1,1,', b'R21,2,0,1,'):
    ui.query()
    reply(snapshot.replace(b'R21,3,2,1,', invalid))
    assert '无效' in ui.snapshot.get(), ui.snapshot.get()
print('OK: inconsistent channel bitmaps rejected')
ui.toggle()
assert '4460' not in ui.snapshot.get()
print('OK: live query, split R21, BUSY and disconnect')

ui.link = Port()
ui.send('b')
ui.send('1')
ui.query()
assert ui.link.sent == [b'b'], 'queued behind unacknowledged mode'
reply(b'ARM,1\n', b'MODE,d\n')
ui.send('2')
assert ui.link.sent == [b'b'], 'unrelated replies must not unblock'
reply(b'MODE,b\n')
ui.send('2')
ui.send('?')
assert ui.link.sent == [b'b', b'2']
reply(b'BUSY\n')
ui.send('r')
ui.query()
assert ui.link.sent == [b'b', b'2', b'r']
reply(b'EMPTY\n')
ui.send('?')
reply(b'LIMIT,4500\n')
assert ui.link.sent[-1] == b'?'
ui.link.sent.clear()
print('OK: one outstanding command, match mode, BUSY and empty history')
ui.open_meter()
w = ui.wizard
w.withdraw()
w.read(0)
assert ui.link.sent == [b'v']
reply(b'DC,100,3260,8,3230,10\n')
w.meters[0].set('3300')
w.read(1)
assert '断电' in w.result.get() and ui.link.sent == [b'v']
ui.toggle()
ui.link = Port()
w.read(1)
reply(b'DC,100,4960,8,4930,6\n')
w.meters[1].set('5000')
w.read(2)
reply(b'DC,100,4070,8,4010,81\n')
assert '波动' in w.result.get()
w.read(2)
reply(b'DC,100,4070,8,4010,9\n')
w.meters[2].set('4100')
assert '4010' in w.readings[2].get()
w.calculate()
assert '通过' in w.result.get() and '4460 / 4430' in w.result.get()
w.target.set('4990')
w.same.set(True)
w.apply()
assert '60 mV' in w.result.get() and ui.link.sent == [b'v']*3
w.target.set('4500')
print('OK: 4990 mV too close to K1, no query or threshold command')
w.meters[2].set('4300')
assert '4460' not in w.result.get()
w.calculate()
assert '未通过' in w.result.get()
print('OK: J9 reconnect, K1/K4 readings, unstable rejection, pass/fail and stale preview')

w.same.set(True)
w.apply()
assert ui.link.sent == [b'v']*3
w.meters[2].set('4100')
w.apply()
assert ui.link.sent == [b'v']*3  # editing invalidates same-board confirmation
w.same.set(True)
w.apply()
assert ui.link.sent[-1] == b'q'
reply(b'STAT,b,51,40,60,1,1\n')
assert ui.link.sent[-1] == b'q'
reply(snapshot.replace(b',2,1,', b',2,0,'))
assert ui.link.sent[-1] == b'!BBGMBBEOCC\n'
reply(b'SET,4460,4431\n')
assert '未确认' in w.result.get()
w.same.set(True)
w.apply()
reply(snapshot.replace(b',2,1,', b',2,0,'))
reply(b'SET,4460,', b'4430\n')
assert '板端已确认' in w.result.get()
print('OK: explicit physical threshold, compatible query, exact framed limits and matching ACK')

import json
import tempfile
work = Path(__file__).resolve().parents[2] / 'build/r211/ui'
work.mkdir(exist_ok=True, parents=True)
with tempfile.TemporaryDirectory(dir=work) as folder:
    path = Path(folder) / 'report.json'
    w.save(path)
    report = json.loads(path.read_text(encoding='utf-8'))
    assert report['receipt'] == 'SET,4460,4430'
    assert report['points'][1]['dc'] == 'DC,100,4960,8,4930,6'
    assert report['target_mV'] == 4500 and report['passed']
    assert report['raw_limits_mV'] == [4460, 4430]
    w.meters[2].set('4300')
    path = path.with_name('failed.json')
    w.save(path)
    report = json.loads(path.read_text(encoding='utf-8'))
    assert not report['passed'] and report['receipt'] is None and report['raw_limits_mV'] is None
print('OK: report includes raw readings, result, optional confirmation, invalidation')

w.meters[2].set('4100')
w.same.set(True)
w.apply()
w.target.set('4400')
w.same.set(True)
before = list(ui.link.sent)
ui.send('1')
assert ui.link.sent == before, 'editing must still drain the pending reply'
reply(snapshot.replace(b',2,1,', b',2,0,'))
assert ui.link.sent[-1] == b'q', 'edited inputs must cancel pending writes'
w.apply()
reply(snapshot)
assert ui.link.sent[-1] == b'q' and '后窗' in w.result.get()
w.same.set(True)
w.apply()
reply(snapshot.replace(b',2,1,', b',2,0,'))
reply(b'SETERR\n')
assert '未确认' in w.result.get()
w.same.set(True)
w.apply()
reply(snapshot.replace(b',2,1,', b',2,0,'))
w.target.set('4500')
reply(b'SET,4360,4330\n')
assert '板端已确认' not in w.result.get()
print('OK: post-trigger, SETERR, editing during query and ACK')

reply(b'LIMIT,4460,4430\n')
assert '4460 / 4430' in ui.status['text']
w.same.set(True)
w.apply()
reply(b'R21,1,2,0,4500,4500,d,0,1,0,0,0,0,0,1,1,0,0,0\n')
assert ui.link.sent[-1] == b'q' and '未确认' in w.result.get()
w.same.set(True)
w.apply()
reply(b'R21,1,1,0,4500,4500,d,4097,1,0,0,0,0,0,1,1,0,0,0\n')
assert '未确认' in w.result.get()
w.same.set(True)
w.apply()
assert ui.link.sent[-1] == b'q'
import time
time.sleep(3.05)
reply(snapshot.replace(b',2,1,', b',2,0,'))
assert ui.link.sent[-1] == b'q' and '未确认' in w.result.get()
w.same.set(True)
w.apply()
reply(b'PT RAM ONLY\n', snapshot.replace(b',2,1,', b',2,0,'))
assert ui.link.sent[-1] == b'q' and not w.same.get(), 'reuse after RAM fallback'
w.same.set(True)
prior = len(ui.link.sent)
w.apply()
assert len(ui.link.sent) == prior and '重新' in w.result.get()
for i, voltage, dc in [(1,'5000',b'DC,100,4960,8,4930,6\n'), (2,'4100',b'DC,100,4070,8,4010,9\n')]:
    w.read(i)
    reply(dc)
    w.meters[i].set(voltage)
w.same.set(True)
w.apply()
reply(snapshot.replace(b',2,1,', b',2,0,'))
assert ui.link.sent[-1] == b'!BBGMBBEOCC\n'
time.sleep(3.05)
ui.poll()
assert ui.link.sent[-1] == b'q', 'lost SET must read back without retransmission'
reply(snapshot.replace(b',2,1,', b',0,0,'))
assert '未确认' in w.result.get() and '一致' in w.result.get()
assert '布防 无' in ui.snapshot.get() and w.receipt is None
print('OK: lost SET receipt, single readback, matching limits still unarmed')
w.same.set(True)
w.apply()
reply(b'PT READY\n', snapshot.replace(b',2,1,', b',2,0,'))
assert ui.link.sent[-1] == b'q' and not w.same.get()
print('OK: limits, malformed status, timeout and restart')

ui.close()
