"""Offline UI and fragmented serial lines. No physical device."""
from pathlib import Path
import sys
import tkinter as tk
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio_f import Candidate, message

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
root.update_idletasks()
ui.close()
print('Studio F controls and split UART lines OK')
