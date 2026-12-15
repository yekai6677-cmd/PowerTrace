"""Rev F candidate console. Reuse Studio's PT1 decoder, chart and CSV writer."""
from pathlib import Path
import sys
import tkinter as tk

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'studio'))
from studio import Studio, Decoder, BG, FG, PANEL, MINT

MODES = {'b': '连发', 'd': '摘要', 'l': '整帧'}


def message(text):
    values = text.strip().split(',')
    kind = values[0]
    if kind == 'SAVED':
        _, seq, a, b, us = values
        width = ('≥' if us.endswith('+') else '') + f'{int(us.rstrip("+"))/1000:g}'
        return (f'已存入板载 Flash  #{int(seq)}    CH1 最低 {int(a)} mV    '
                f'CH2 最低 {int(b)} mV    欠压 {width} ms    点击「最近一条」读取波形')
    if kind == 'STAT':
        _, mode, seq, last, peak, errors, storage = values
        return (f'{MODES[mode]}模式    最新 #{int(seq)}    事件停采 {int(last)} ms    '
                f'最长 {int(peak)} ms    采集异常 {int(errors)} 次    '
                + ('Flash 可用' if storage == '1' else '仅串口'))
    if kind == 'MODE':
        return '已切换至' + MODES[values[1]] + '模式'
    return {'OVERRUN': '采集异常，当前窗口已丢弃', 'PT RAM ONLY': 'Flash 不可用，改为发送整帧',
            'EMPTY': '记录不存在或头部无效', 'CORRUPT': '校验或读取失败，记录已丢弃',
            'PT READY': '记录仪已就绪'}.get(kind)


class Candidate(Studio):
    def __init__(self, root):
        super().__init__(root)
        root.title('PowerTrace Studio  ·  Rev F 候选版')
        bar = tk.Frame(root, bg=BG)
        bar.pack(before=self.graph, fill='x', padx=24, pady=(12, 0))
        for label, cmd in [('摘要模式', 'd'), ('连发模式', 'b'), ('整帧模式', 'l'), ('读取状态', 's')]:
            tk.Button(bar, text=label, bg=PANEL, fg=FG, relief='flat', padx=12, pady=5,
                      command=lambda c=cmd: self.send(c)).pack(side='left', padx=(0, 7))
        tk.Label(bar, text='连发时暂缓刷新屏幕，读历史会暂停采集', fg=MINT, bg=BG).pack(side='left')
        self.status['text'] = '离线演示使用合成数据。连接后可读状态，摘要模式需按「最近一条」取回整帧。'

    def reader(self, link, session):
        dec = Decoder()
        buf = b''
        while link.is_open:
            try:
                chunk = link.read_until(b'\n', 128)
                if not chunk:
                    continue
                buf += chunk
                if len(buf) > 160:
                    raise ValueError('串口行超长')
                if not buf.endswith(b'\n'):
                    continue
                line, buf = buf.decode('ascii'), b''
                status = message(line)
                if status:
                    dec = Decoder()
                    self.q.put((session, status))
                    continue
                event = dec.line(line)
                if event:
                    self.q.put((session, event))
            except (ValueError, KeyError, IndexError):
                buf, dec = b'', Decoder()
                self.q.put((session, '无效串口帧，已丢弃'))
            except Exception as error:
                self.q.put((session, error))
                break


if __name__ == '__main__':
    window = tk.Tk()
    Candidate(window)
    window.mainloop()
