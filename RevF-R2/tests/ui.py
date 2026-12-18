"""Offline UI and fragmented serial lines. No physical device."""
from pathlib import Path
import sys
import tkinter as tk
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio_f import Candidate, message
from trace import Trace
if not __debug__:
    raise SystemExit('Disable -O')

class Fake:
    def __init__(self):
        self.chunks = iter([b'SAVED,51,3327,4', b'990,80000+\n', b'STAT,b,51,40,60,1,1\n',
                            b'CORRUPT,0\n', b'MODE,b\n'])
        self.is_open = True

    def read_until(self, sep, size):
        line = next(self.chunks, None)
        if line is None:
            self.is_open = False
        return line or b''

root = tk.Tk()
root.withdraw()
ui = Candidate(root)
ui.reader(Fake(), 0)
lines = [ui.q.get_nowait()[1] for _ in range(4)]
assert '≥80 ms' in lines[0] and '60 ms' in lines[1] and '丢弃' in lines[2] and '连发' in lines[3]
assert message('PT1,1,2,4500,10000,200,1000') is None
assert 'CH2 触发' in message('SAVED,1,4990,3327,5000,2')
assert '任意路' in message('STAT,b,51,40,60,1,1,3,0')
assert 'CH2' in message('ARM,2')
link = Fake()
frame = [b'PT1,1,2,4500,10000,200,1000\n'] + [b'4990,4990\n']*200 + [b'4990,3327\n']*50 + [b'4990,4990\n']*750 + [b'END,9896850\n']
link.chunks = iter([b'TRI', b'G,1,2\n'] + frame)
ui.reader(link, 0)
event = ui.q.get_nowait()[1]
assert isinstance(event, Trace) and event.metrics() == ([4990,3327], 5.0, False)
ui.show(event)
assert 'CH2 触发' in ui.source['text'] and '5.0 ms' in ui.stats['text']
work = Path(__file__).resolve().parents[2] / "build/r2fw"
work.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(dir=work) as temp:
    path = Path(temp) / "event.csv"
    event.write(path)
    ui.show(Trace.read(path))
    assert 'CH2 触发' in ui.source['text'] and ui.item.metrics()[1] == 5.0
for bad in [b'TRIG,2,2\n', b'TRIG,1,1\n']:
    link = Fake()
    link.chunks = iter([bad] + frame)
    ui.reader(link, 0)
    assert '丢弃' in ui.q.get_nowait()[1] and ui.q.empty()
link = Fake()
link.chunks = iter([b'TRIG,1,2\n'] + frame[:-1] + [b'CORRUPT,0\n'])
ui.reader(link, 0)
assert '丢弃' in ui.q.get_nowait()[1] and ui.q.empty()
assert '波动' in message('DC,100,4100,900,4111,9')
assert '重读' in message('DCWAIT,61')
class Cable:
    def write(self, data):
        assert data == b'v'
    def close(self):
        pass

ui.open_calibration()
dialog = ui.calibration
dialog.withdraw()
ui.link = Cable()
ui.read_dc(0)
link = Fake()
link.chunks = iter([b'DC,100,32', b'60,8,3230,10\n'])
ui.reader(link, ui.session)
ui.poll()
assert dialog.dcs[0].get() == "DC,100,3260,8,3230,10"
dialog.meters[0].set('3300')
ui.toggle()
assert dialog.meters[0].get() == '3300' and dialog.dcs[0].get().startswith('DC,100')
ui.link = Cable()
ui.read_dc(1)
link = Fake()
link.chunks = iter([b'DC,100,4990,8,4930,200\n'])
ui.reader(link, ui.session)
ui.poll()
assert not dialog.dcs[1].get()
dialog.meters[1].set('5000')
dialog.dcs[1].set("DC,100,4960,8,4930,6")
dialog.meters[2].set('4100')
dialog.dcs[2].set("DC,100,4070,8,4010,9")
dialog.calculate()
assert '-20.0' in dialog.result.get()
dialog.meters[2].set("4000")
assert '-20.0' not in dialog.result.get()
print('OK: DC lines, reconnect, calibration, unstable rejection and result invalidation')
root.update_idletasks()
ui.close()
print('OK: R2 controls, split UART, R1 messages, CH2 metrics, CSV, mismatched/corrupt frames')
