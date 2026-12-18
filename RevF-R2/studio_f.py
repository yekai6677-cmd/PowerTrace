"""Rev F R2 console. Reuse Studio's PT1 decoder, chart and CSV writer."""
from pathlib import Path
import sys
import queue
from time import monotonic
import tkinter as tk
from tkinter import filedialog, ttk
from calibration import (LEVELS, MAX_SPREAD, parse_dc, fit, coefficients_text,
                         export_wave, load_report, save_report)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'studio'))
from studio import Studio, Decoder, Trace, BG, FG, PANEL, MINT

ARM = {'1': 'CH1', '2': 'CH2', '3': '任意路'}
MODES = {'b': '连发', 'd': '摘要', 'l': '整帧'}


def message(text):
    values = text.strip().split(',')
    kind = values[0]
    if kind == 'DCWAIT':
        return f'仅 {int(values[1])} 对数据，等待电压稳定后重读'
    if kind == 'DC':
        means, spreads = parse_dc(text)
        hint = '波动过大，请稳定后重读' if max(spreads) > MAX_SPREAD else '100 对读数'
        return (f'{hint}    CH1 均值 {means[0]} mV，极差 {spreads[0]} mV    '
                f'CH2 均值 {means[1]} mV，极差 {spreads[1]} mV')
    if kind == 'SAVED':
        if len(values) == 5:  # R1
            values.append('1')
        _, seq, a, b, us, channel = values
        if channel not in ('1', '2'):
            raise ValueError('无效触发通道')
        width = ('≥' if us.endswith('+') else '') + f'{int(us.rstrip("+"))/1000:g}'
        return (f'已存 #{int(seq)}    CH{channel} 触发    CH1 最低 {int(a)} mV    '
                f'CH2 最低 {int(b)} mV    欠压 {width} ms    点击「最近一条」读取波形')
    if kind == 'STAT':
        if len(values) == 7:  # R1
            values.extend(['1', None])
        _, mode, seq, last, peak, errors, storage, arm, tx_errors = values
        tx = '' if tx_errors is None else f'发送异常 {int(tx_errors)} 次    '
        return (f'{MODES[mode]}模式    {ARM[arm]}触发    最新 #{int(seq)}    事件停采 {int(last)} ms    '
                f'最长 {int(peak)} ms    采集异常 {int(errors)} 次    {tx}'
                + ('Flash 可用' if storage == '1' else '仅串口'))
    if kind == 'ARM':
        return '已设置触发通道为' + ARM[values[1]]
    if kind == 'LIMIT':
        return f'当前门限 {int(values[1])} mV'
    if kind == 'MODE':
        return '已切换至' + MODES[values[1]] + '模式'
    return {'OVERRUN': '采集异常，当前窗口已丢弃', 'PT RAM ONLY': 'Flash 不可用，改为发送整帧',
            'EMPTY': '记录不存在或头部无效', 'CORRUPT': '校验或读取失败，记录已丢弃',
            'PT READY': '记录仪已就绪'}.get(kind)


class TriggeredTrace(Trace):
    def metrics(self):
        self.check()
        channel = int(self.source[-1]) - 1
        if channel >= len(self.rows[0]):
            raise ValueError('触发通道与波形不符')
        low = 0
        for pair in self.rows[200:]:
            if pair[channel] >= self.limit:
                break
            low += 1
        if low < 3:
            raise ValueError('触发通道缺少连续三个低点')
        return [min(c) for c in zip(*self.rows[200:])], low / 10, low == 800


class CalibrationDialog(tk.Toplevel):
    """Non-modal so the main window can reconnect after changing J9."""
    def __init__(self, owner):
        super().__init__(owner.root, bg=BG)
        self.owner = owner
        self.title('万用表两点校准 · 仅在电脑端计算')
        self.protocol('WM_DELETE_WINDOW', self.withdraw)
        panel = tk.Frame(self, bg=BG, padx=18, pady=16)
        panel.pack()
        self.result = tk.StringVar()
        self.meters, self.dcs = [], []

        def label(text, row, col=0, span=4):
            tk.Label(panel, text=text, justify='left', bg=BG, fg=FG).grid(
                row=row, column=col, columnspan=span, sticky='w', pady=5, padx=5)

        label('断开外部输入，断电切至自测。万用表调直流电压档，测 TP1 相对 TP2。切换 J9 必须断电。\n'
              '低档短接 J9，不按键。再断电取下 J9，重新连接串口，按 K1 测高档，长按 K4 测中间档。\n'
              '各档等表值稳定后读板，输入实际毫伏值。也可粘贴保存的 DC 原始行。', 0)
        for col, title in enumerate(('自测档位', '万用表 / mV', 'DC 行 · 样本数、两路均值及极差 / mV', '')):
            label(title, 1, col, 1)
        for i, name in enumerate(LEVELS):
            label(name, 2+i, 0, 1)
            for col, width, fields in [(1, 12, self.meters), (2, 38, self.dcs)]:
                value = tk.StringVar()
                value.trace_add('write', self.invalidate)
                fields.append(value)
                ttk.Entry(panel, width=width, textvariable=value).grid(row=2+i, column=col, padx=5)
            ttk.Button(panel, text='读取本档', command=lambda i=i: owner.read_dc(i)).grid(
                row=2+i, column=3, padx=5, pady=3)
        label('独立核验档', 5, 0, 1)
        self.check = ttk.Combobox(panel, values=LEVELS, state='readonly', width=12)
        self.check.grid(row=5, column=1)
        self.check.current(2)
        self.check.bind('<<ComboboxSelected>>', self.invalidate)
        label('其余两档拟合。误差 = 核验校正值 − 表值。', 5, 2, 2)
        actions = tk.Frame(panel, bg=BG)
        actions.grid(row=6, columnspan=4, pady=10)
        for title, action in [('拟合并核验', self.calculate), ('保存 JSON', self.save),
                              ('载入 JSON', self.load), ('另存当前波形 CSV', self.wave)]:
            ttk.Button(actions, text=title, command=action).pack(side='left', padx=5)
        tk.Label(panel, textvariable=self.result, bg=BG, fg=MINT, justify='left',
                 height=3, wraplength=620).grid(row=7, columnspan=4, sticky='w')
        label('窗口关闭后本次输入仍保留。退出软件前请保存 JSON。只对同一块板使用校准值。', 8)

    def invalidate(self, *_):
        self.result.set('')

    def calculate(self):
        try:
            rows = [(m.get(), d.get()) for m, d in zip(self.meters, self.dcs)]
            report = fit(rows, self.check.current())
            self.result.set(coefficients_text(report))
            return report
        except ValueError as exc:
            self.result.set(str(exc))

    def save(self):
        report = self.calculate()
        if report:
            self.write_copy(report, '.json', 'calibration')

    def wave(self):
        report = self.calculate()
        if report:
            self.write_copy(report, '.csv', f'corrected-{self.owner.item.seq}')

    def write_copy(self, report, extension, name):
        path = filedialog.asksaveasfilename(parent=self, defaultextension=extension,
                                            initialfile=name+extension, confirmoverwrite=False)
        if path:
            try:
                if extension == '.json':
                    save_report(path, report)
                else:
                    export_wave(path, report, self.owner.item)
                self.result.set('已另存 ' + path)
            except FileExistsError:
                self.result.set('文件已存在，请另选文件名，保留原始记录')
            except (OSError, ValueError) as exc:
                self.result.set(str(exc))

    def load(self):
        path = filedialog.askopenfilename(parent=self, filetypes=[('校准记录', '*.json')])
        if path:
            try:
                report = load_report(path)
                self.owner.pending = None
                for i, p in enumerate(report['points']):
                    self.meters[i].set(str(p['meter_mV']))
                    self.dcs[i].set(p['dc'])
                self.check.current(report['check'])
                self.calculate()
            except (OSError, ValueError) as exc:
                self.result.set(str(exc))


class Candidate(Studio):
    def __init__(self, root):
        self.dc_queue = queue.Queue()
        self.calibration = self.pending = None
        super().__init__(root)
        root.title('PowerTrace Studio  ·  Rev F R2')
        bar = tk.Frame(root, bg=BG)
        bar.pack(before=self.graph, fill='x', padx=24, pady=(12, 0))
        for label, cmd in [('摘要模式', 'd'), ('连发模式', 'b'), ('整帧模式', 'l'), ('读取状态', 's'),
                           ('CH1 触发', '1'), ('CH2 触发', '2'), ('任意路触发', 'a')]:
            tk.Button(bar, text=label, bg=PANEL, fg=FG, relief='flat', padx=8, pady=5,
                      command=lambda c=cmd: self.send(c)).pack(side='left', padx=(0, 7))
        for title, action in [('读稳态', self.read_dc), ('两点校准', self.open_calibration)]:
            tk.Button(bar, text=title, command=action, bg=MINT, fg=BG, relief='flat',
                      padx=8, pady=5).pack(side='left', padx=(0, 7))
        self.status['text'] = '离线演示使用合成数据。连接后可读状态，摘要模式需按「最近一条」取回整帧。'

    def open_calibration(self):
        if self.calibration is None:
            self.calibration = CalibrationDialog(self)
        self.calibration.deiconify()
        self.calibration.lift()

    def toggle(self):
        self.pending = None
        super().toggle()

    def read_dc(self, slot=None):
        if self.pending:
            hint = '请等待上次读取完成'
        elif not self.link:
            hint = '请先连接主机，或粘贴 DC 记录'
        else:
            hint = '等待读取稳态电压'
            if slot is not None:
                self.calibration.dcs[slot].set('')
            self.pending = (slot, monotonic()+3)
            self.send('v')
        self.status['text'] = hint
        if slot is not None:
            self.calibration.result.set(hint)

    def finish_dc(self, text, line=None):
        self.status['text'] = text
        if self.pending and self.pending[0] is not None:
            if line and line.startswith('DC,') and max(parse_dc(line)[1]) <= MAX_SPREAD:
                self.calibration.dcs[self.pending[0]].set(line)
            self.calibration.result.set(text)
        self.pending = None

    def poll(self):
        super().poll()
        if self.pending and monotonic() > self.pending[1]:
            self.finish_dc('稳态读取超时，请确认连接和 R2 固件后重试')
        while not self.dc_queue.empty():
            session, status, line = self.dc_queue.get()
            if session == self.session:
                self.finish_dc(status, line)

    def show(self, t, remember=True):
        tagged = t.source in ('UART-CH1', 'UART-CH2')
        if tagged and not isinstance(t, TriggeredTrace):  # CSV round trip
            t = TriggeredTrace(t.seq, t.limit, t.rows, t.source)
            t.metrics()
        super().show(t, remember)
        if tagged:
            self.source['text'] = f'串口记录    #{t.seq}    {t.source[-3:]} 触发'
        elif t.source == 'UART':
            self.source['text'] += '    无触发标记，按 CH1 统计'

    def reader(self, link, session):
        dec = Decoder()
        trigger = None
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
                if line.startswith('TRIG,'):
                    _, seq, ch = line.strip().split(',')
                    if ch not in ('1', '2'):
                        raise ValueError('无效触发通道')
                    dec, trigger = Decoder(), (int(seq), ch)
                    continue
                status = message(line)
                if status:
                    dec, trigger = Decoder(), None
                    if line.startswith(('DC,', 'DCWAIT,')):
                        self.dc_queue.put((session, status, line.strip()))
                    else:
                        self.q.put((session, status))
                    continue
                event = dec.line(line)
                if event:
                    if isinstance(event, Trace) and trigger:
                        seq, ch = trigger
                        if seq != event.seq:
                            raise ValueError('触发编号不匹配')
                        event = TriggeredTrace(seq, event.limit, event.rows, 'UART-CH' + ch)
                        event.metrics()
                    trigger = None
                    self.q.put((session, event))
            except (ValueError, KeyError, IndexError):
                buf, dec, trigger = b'', Decoder(), None
                self.q.put((session, '无效串口帧，已丢弃'))
            except Exception as error:
                self.q.put((session, error))
                break


if __name__ == '__main__':
    window = tk.Tk()
    Candidate(window)
    window.mainloop()
