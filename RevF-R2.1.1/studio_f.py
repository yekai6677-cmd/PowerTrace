"""Rev F R2.1.1 console. Reuse Studio's PT1 decoder, chart and CSV writer."""
from pathlib import Path
import sys
import queue
from time import monotonic
import tkinter as tk
from tkinter import filedialog, ttk
import meter
from calibration import (LEVELS, MAX_SPREAD, parse_dc, fit, coefficients_text,
                         export_wave, load_report, save_report)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'studio'))
from studio import Studio, Decoder, Trace, BG, FG, PANEL, MINT

ARM = {'1': 'CH1', '2': 'CH2', '3': '任意路'}
MODES = {'b': '连发', 'd': '摘要', 'l': '整帧'}


def message(text):
    values = text.strip().split(',')
    kind = values[0]
    if kind == 'BUSY':
        return '后窗采集中，配置被拒绝，请稍后重试'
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
        if len(values) == 3:
            return f'门限 CH1 / CH2  {int(values[1])} / {int(values[2])} mV'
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
                if self.owner.pending:
                    raise ValueError('请等待读取完成后再载入')
                for i, p in enumerate(report['points']):
                    self.meters[i].set(str(p['meter_mV']))
                    self.dcs[i].set(p['dc'])
                self.check.current(report['check'])
                self.calculate()
            except (OSError, ValueError) as exc:
                self.result.set(str(exc))


class MeterDialog(tk.Toplevel):
    def __init__(self, owner):
        super().__init__(owner.root, bg=BG)
        self.owner = owner
        self.title('R2.1 · 万用表稳态核验')
        self.protocol('WM_DELETE_WINDOW', self.dismiss)
        self.result = tk.StringVar()
        self.target = tk.StringVar(value='4500')
        self.same = tk.BooleanVar()
        self.meters, self.readings = [], []
        self.lines, self.sessions = ['']*3, [None]*3
        frame = tk.Frame(self, bg=BG, padx=16, pady=12)
        frame.pack()

        def label(text, row, col=0, span=4):
            tk.Label(frame, text=text, bg=BG, fg=FG, justify='left').grid(
                row=row, column=col, columnspan=span, sticky='w', padx=4, pady=4)

        label('① 拔掉 USB 与外部输入。断电确认 SW1 自测档，万用表直流电压档，红接 TP1，黑接 TP2。\n'
              '② 断电短接 J9，松开全部按键，再接 USB 和串口。等表稳定，读取低档并填表值。\n'
              '③ 断开串口并拔 USB，取下 J9，复电重连。按 K1 回高档，最后按住 K4 核验中档。\n'
              '每次须在同一稳态读表与读板。只核对 K4 稳态点，不代表全量程精度或脉宽达标。', 0)
        for col, title in enumerate(('档位', '表值 / mV', 'CH1 均值 / 极差     CH2 均值 / 极差  (mV)')):
            label(title, 1, col, 1)
        for i, name in enumerate(LEVELS):
            label(name, 2+i, 0, 1)
            m, r = tk.StringVar(), tk.StringVar(value='待读取')
            self.meters.append(m)
            self.readings.append(r)
            ttk.Entry(frame, width=10, textvariable=m).grid(row=2+i, column=1)
            tk.Label(frame, textvariable=r, bg=BG, fg=MINT).grid(row=2+i, column=2)
            ttk.Button(frame, text='读取本档', command=lambda i=i: self.read(i)).grid(
                row=2+i, column=3, pady=3)
        label('目标 / mV', 5, 0, 1)
        ttk.Entry(frame, width=10, textvariable=self.target).grid(row=5, column=1)
        label('J9 / K1 两点拟合，K4 两路误差须在 ±100 mV 内。', 5, 2, 2)
        ttk.Checkbutton(frame, text='确认三档与当前连接均为同一块板。门限仅临时生效，重启恢复默认。',
                        variable=self.same).grid(row=6, columnspan=4, pady=5)
        actions = tk.Frame(frame, bg=BG)
        actions.grid(row=7, columnspan=4, pady=8)
        ttk.Button(actions, text='核验与预览', command=self.calculate).pack(side='left')
        ttk.Button(actions, text='下发临时门限', command=self.apply).pack(side='left', padx=8)
        ttk.Button(actions, text='保存核验 JSON', command=self.save).pack(side='left')
        tk.Label(frame, textvariable=self.result, bg=BG, fg=MINT, justify='left',
                 height=4, wraplength=690).grid(row=8, columnspan=4, sticky='w')
        for value in self.meters + [self.target]:
            value.trace_add('write', self.invalidate)

    def invalidate(self, *_):
        self.result.set('')
        self.same.set(False)
        self.receipt = None
        if self.owner.pending and self.owner.pending[0] in ('verify', 'ack', 'readback'):
            kind, deadline, _ = self.owner.pending
            # Do not reuse the reply for a different request after an edit.
            self.owner.pending = ('command', deadline, '!' if kind == 'ack' else 'q')
            self.result.set('门限未确认，请查询快照')

    def dismiss(self):
        if self.owner.pending and self.owner.pending[0] in ('verify', 'ack', 'readback'):
            self.invalidate()
        self.withdraw()

    def apply(self):
        try:
            if self.owner.pending:
                raise ValueError('请等待上次操作完成')
            if not self.same.get() or not self.owner.link or self.sessions[2] != self.owner.session:
                raise ValueError('请在当前连接重新读取 K1 和 K4，并勾选确认同板')
            limits = meter.threshold(self.rows(), self.target.get())
            self.receipt = None
            self.result.set('正在确认 R2.1 固件')
            self.owner.request('verify', 'q', limits)
        except ValueError as exc:
            self.result.set(str(exc))

    def accept(self, kind, limits, line):
        a, b = limits
        if kind == 'verify' and isinstance(line, meter.Snapshot) and self.same.get():
            if not line.post:
                self.owner.snapshot.set('正在设置门限，请在设置后重新查询布防状态')
                self.result.set('等待板端确认')
                self.owner.request('ack', meter.command(a, b), limits)
                return
            line = 'BUSY'
        self.same.set(False)
        if kind == 'ack' and line == f'SET,{a},{b}':
            self.receipt = line
            self.result.set(f'板端已确认 CH1 / CH2  {a} / {b} mV。请查询快照确认布防，重启恢复默认')
        else:
            reason = message('BUSY') if line == 'BUSY' else '输入改变、超时或响应异常'
            self.result.set('门限未确认，请查询快照。' + reason)

    def read(self, i):
        if self.owner.pending or not self.owner.link:
            self.result.set('请先连接，并等待上次读取完成')
            return
        if i and (not self.lines[0] or self.sessions[0] == self.owner.session):
            self.result.set('请先采 J9，断开串口、断电取下 J9、复电重连后再读')
            return
        if i == 2 and self.sessions[1] != self.owner.session:
            self.result.set('请在本次连接先读 K1 高档')
            return
        for j in range(i, 3):
            self.lines[j], self.sessions[j] = '', None
            self.meters[j].set('')
            self.readings[j].set('待读取')
        self.result.set('等待读取稳态电压')
        self.owner.request('meter', 'v', i)

    def receive(self, i, text, line):
        self.result.set(text)
        if line and line.startswith('DC,'):
            means, spreads = parse_dc(line)
            if max(spreads) <= MAX_SPREAD and all(0 < v <= 12000 for v in means):
                self.lines[i], self.sessions[i] = line, self.owner.session
                self.readings[i].set('       '.join(f'{m} / {s}' for m, s in zip(means, spreads)))
            elif max(spreads) <= MAX_SPREAD:
                self.result.set('读数超出自测范围，请检查接线后重读')

    def rows(self):
        return [(m.get(), line) for m, line in zip(self.meters, self.lines)]

    def save(self, path=None):
        if self.owner.pending:
            self.result.set('请等待操作完成后再保存')
            return
        report = self.calculate()
        if not report:
            return
        target = self.target.get()
        try:
            limits = meter.threshold(self.rows(), target)
        except ValueError:
            limits = None
        report.update(scope='R2.1.1 K4 steady-state only', target_input=target,
                      target_mV=int(target) if limits else None,
                      raw_limits_mV=limits, receipt=self.receipt)
        if path is None:
            path = filedialog.asksaveasfilename(parent=self, defaultextension='.json',
                                                initialfile='meter-r21.json', confirmoverwrite=False)
        if path:
            try:
                save_report(path, report)
                self.result.set('已保存核验记录 ' + str(path))
            except FileExistsError:
                self.result.set('文件已存在，请另选文件名')
            except (OSError, ValueError) as exc:
                self.result.set(str(exc))

    def calculate(self):
        try:
            rows = self.rows()
            report = meter.assess(rows)
            hint = '未通过，禁止下发'
            if report['passed']:
                try:
                    a, b = meter.threshold(rows, self.target.get())
                    hint = f'通过，原始门限 CH1 / CH2  {a} / {b} mV'
                except ValueError as exc:
                    hint = f'通过。{exc}'
            self.result.set(coefficients_text(report) + '\nK4 稳态核验' + hint)
            return report
        except ValueError as exc:
            self.result.set(str(exc))


def is_reply(cmd, line):
    if line == 'BUSY':
        return True
    if cmd == 'q':
        return line.startswith('R21,')
    if cmd == '!':
        return line.startswith(('SET,', 'SETERR'))
    if cmd in MODES:
        return line == 'MODE,' + cmd
    if cmd in ('1', '2', 'a'):
        return line == 'ARM,' + ('3' if cmd == 'a' else cmd)
    if cmd in ('+', '-', '?'):
        return line.startswith('LIMIT,')
    if cmd == 's':
        return line.startswith('STAT,')
    return cmd in ('r', '<') and line.startswith(('END,', 'EMPTY', 'CORRUPT,'))


class Candidate(Studio):
    def __init__(self, root):
        self.dc_queue = queue.Queue()
        self.calibration = self.pending = None
        self.wizard = None
        super().__init__(root)
        root.title('PowerTrace Studio  ·  Rev F R2.1.1')
        bar = tk.Frame(root, bg=BG)
        bar.pack(before=self.graph, fill='x', padx=24, pady=(12, 0))
        for label, cmd in [('摘要', 'd'), ('连发', 'b'), ('整帧', 'l'), ('旧状态', 's'),
                           ('CH1 触发', '1'), ('CH2 触发', '2'), ('任意路', 'a')]:
            tk.Button(bar, text=label, bg=PANEL, fg=FG, relief='flat', padx=8, pady=5,
                      command=lambda c=cmd: self.send(c)).pack(side='left', padx=(0, 7))
        for title, action in [('读稳态', self.read_dc), ('旧版校准', self.open_calibration),
                              ('状态快照', self.query), ('万用表向导', self.open_meter)]:
            tk.Button(bar, text=title, command=action, bg=MINT, fg=BG, relief='flat',
                      padx=8, pady=5).pack(side='left', padx=(0, 7))
        self.snapshot = tk.StringVar(value='R2.1 状态快照 · 手动查询，不停采')
        tk.Label(root, textvariable=self.snapshot, bg=BG, fg=MINT, justify='left',
                 anchor='w').pack(before=self.graph, fill='x', padx=24, pady=(6, 0))
        self.status['text'] = '离线演示使用合成数据。摘要模式需按「最近一条」取回整帧。'

    def query(self):
        if self.link and not self.pending:
            self.snapshot.set('等候 R2.1 快照…')
            self.request('snapshot', 'q')
        else:
            self.status['text'] = '请连接主机并等待上次操作完成'

    def request(self, kind, cmd, data=None):
        self.pending = (kind, monotonic()+3, data)
        super().send(cmd)

    def send(self, cmd):
        if self.pending:
            self.status['text'] = '请等待上次操作完成'
        elif not self.link:
            self.status['text'] = '请先连接主机'
        else:
            if self.wizard and cmd in '+-':
                self.wizard.invalidate()
            if cmd != 's':
                self.snapshot.set('操作后请重新查询布防状态')
            self.request('command', cmd, cmd)

    def open_meter(self):
        if self.wizard is None:
            self.wizard = MeterDialog(self)
        self.wizard.deiconify()
        self.wizard.lift()

    def open_calibration(self):
        if self.calibration is None:
            self.calibration = CalibrationDialog(self)
        self.calibration.deiconify()
        self.calibration.lift()

    def toggle(self):
        self.pending = None
        if self.wizard:
            self.wizard.invalidate()
        self.snapshot.set('R2.1 状态快照 · 手动查询，不停采')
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
            self.request(slot, 'v')
        self.status['text'] = hint
        if slot is not None:
            self.calibration.result.set(hint)

    def finish_dc(self, text, line=None):
        self.status['text'] = text
        if self.pending and self.pending[0] == 'meter':
            self.wizard.receive(self.pending[2], text, line)
        elif self.pending and self.pending[0] is not None:
            if line and line.startswith('DC,') and max(parse_dc(line)[1]) <= MAX_SPREAD:
                self.calibration.dcs[self.pending[0]].set(line)
            self.calibration.result.set(text)
        self.pending = None

    def poll(self):
        super().poll()
        if self.pending and monotonic() > self.pending[1]:
            kind, _, data = self.pending
            if kind == 'command':
                self.pending = None
                self.status['text'] = '命令未确认，等待串口空闲后再查询'
            elif kind in ('snapshot', 'verify', 'ack'):
                self.pending = None
                if kind != 'ack':
                    self.snapshot.set('状态查询超时，请确认 R2.1 固件')
                if kind != 'snapshot':
                    self.wizard.accept(kind, data, '')
                if kind == 'ack' and self.link:
                    self.wizard.result.set('SET 回执未确认，正在查询当前门限')
                    self.request('readback', 'q', data)
            elif kind == 'readback':
                self.pending = None
                self.snapshot.set('回读超时，请手动查询')
                self.wizard.result.set('门限未确认，未自动重发，请手动查询快照')
            else:
                self.finish_dc('稳态读取超时，请确认连接和 R2 固件后重试')
        while not self.dc_queue.empty():
            session, stamp, status, line = self.dc_queue.get()
            if session != self.session:
                continue
            if line in ('PT READY', 'PT RAM ONLY'):
                self.pending = None
                self.snapshot.set(status + '，请重新查询')
                self.status['text'] = status
                if self.wizard:
                    # RAM ONLY also occurs on a failed boot. Discard stale data in either case.
                    for i in (1, 2):
                        self.wizard.lines[i], self.wizard.sessions[i] = '', None
                        self.wizard.meters[i].set('')
                        self.wizard.readings[i].set('待读取')
                    self.wizard.invalidate()
                    self.wizard.result.set(status + '。请重新读 K1 和 K4 后再下发')
                continue
            if line.startswith(('BUSY', 'MODE,', 'ARM,', 'LIMIT,', 'STAT,', 'EMPTY', 'CORRUPT,')):
                self.status['text'] = status
            if not self.pending or stamp < self.pending[1]-3:
                continue
            kind, _, data = self.pending
            if kind == 'command':
                if is_reply(data, line):
                    self.pending = None
                continue
            if line == 'BUSY' and kind not in ('verify', 'ack'):
                if kind in ('snapshot', 'readback'):
                    if kind == 'readback':
                        self.wizard.result.set('门限未确认，请稍后手动查询')
                    self.pending = None
                    self.snapshot.set(status)
                else:
                    self.finish_dc(status)
                continue
            if line.startswith('R21,') and kind in ('snapshot', 'verify', 'readback'):
                self.snapshot.set(status.text if status else '无效快照，请重新查询')
                self.pending = None
                if kind == 'verify':
                    self.wizard.accept(kind, data, status)
                elif kind == 'readback':
                    match = '一致' if status and status.limits == data else '不一致或无效'
                    self.wizard.result.set(f'SET 回执未确认。回读与请求{match}，请核对快照中的布防状态')
            elif kind in ('verify', 'ack') and line.startswith(('SET', 'BUSY')):
                self.pending = None
                self.wizard.accept(kind, data, line)
            elif kind not in ('snapshot', 'verify', 'ack', 'readback') and line.startswith(('DC,', 'DCWAIT,')):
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
                if len(buf) > 224:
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
                if line.startswith('R21,'):
                    try:
                        status = meter.parse_snapshot(line)
                    except ValueError:
                        status = None
                    self.dc_queue.put((session, monotonic(), status, line.strip()))
                    continue
                if line.startswith(('SET', 'BUSY', 'PT READY', 'PT RAM ONLY')):
                    self.dc_queue.put((session, monotonic(), message(line), line.strip()))
                    continue
                status = message(line)
                if status:
                    dec, trigger = Decoder(), None
                    if line.startswith(('DC,', 'DCWAIT,', 'ARM,', 'MODE,', 'LIMIT,',
                                        'STAT,', 'EMPTY', 'CORRUPT,')):
                        self.dc_queue.put((session, monotonic(), status, line.strip()))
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
                    if isinstance(event, Trace) and line.startswith('END,'):
                        self.dc_queue.put((session, monotonic(), None, line.strip()))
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
