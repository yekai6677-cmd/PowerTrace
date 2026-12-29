"""PowerTrace Studio for the R3 dual-channel recorder. Run as a script."""

import csv
import queue
import sys
import tkinter as tk
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from time import monotonic
from tkinter import filedialog, ttk
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "RevF-R2.1.1"))
from studio_f import BG, FG, MINT, PANEL, Candidate, Trace, TriggeredTrace

import studio
from studio import BLUE, MUTED, ORANGE, demo

FONT = "Microsoft YaHei UI"
GRID = "#283d56"


class Scope(tk.Canvas):
    """All visible samples share the same transform for drawing and inspection."""

    def __init__(self, parent):
        super().__init__(parent, bg=PANEL, highlightthickness=0, width=300, height=210)
        self.wave = None
        self.bind("<Configure>", self.draw)
        self.bind("<Motion>", self.hover)
        self.bind("<Leave>", lambda _: self.delete("cursor"))
        self.bind("<Button-1>", self.pin)
        self.bind("<MouseWheel>", self.wheel)
        self.bind("<ButtonPress-3>", self.start_pan)
        self.bind("<B3-Motion>", self.pan)

    def display(self, wave):
        self.wave, self.mark = wave, None
        self.zoom(1)

    def zoom(self, scale, anchor=200, position=0.5):
        self.scale_factor = scale
        span = 1000 // scale
        self.frame(anchor - round(position * (span - 1)), span)

    def frame(self, start, span):
        start = min(1000 - span, max(0, start))
        self.bounds = start, start + span - 1
        self.draw()

    def position(self, px):
        return max(0, min(1, (px - 60) / max(1, self.winfo_width() - 82)))

    def index(self, px):
        a, b = self.bounds
        return a + round(self.position(px) * (b - a))

    def wheel(self, e):
        factor = max(1, min(16, self.scale_factor * 2 if e.delta > 0 else self.scale_factor // 2))
        self.zoom(factor, self.index(e.x), self.position(e.x))
        self.hover(e)

    def start_pan(self, e):
        self.origin = e.x, self.bounds[0]

    def pan(self, e):
        x, a = self.origin
        span = self.bounds[1] - self.bounds[0] + 1
        self.frame(a + round((x - e.x) * (span - 1) / max(1, self.winfo_width() - 82)), span)

    def pin(self, e):
        self.mark = None if self.mark is not None else self.index(e.x)
        self.draw()
        self.hover(e)

    def draw(self, event=None):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if not self.wave or w < 200 or h < 130:
            return
        a, b = self.bounds
        t = self.wave
        visible = t.rows[a : b + 1]
        lo = min(t.limit, min(map(min, visible)))
        hi = max(t.limit, max(map(max, visible)))
        pad = max(60, (hi - lo) * 0.12)
        bottom, top = max(0, lo - pad), hi + pad

        def x(i):
            return 60 + (i - a) * (w - 82) / (b - a)

        def y(v):
            return h - 34 - (h - 76) * (v - bottom) / (top - bottom)

        for j in range(6):
            v = bottom + j * (top - bottom) / 5
            self.create_line(60, y(v), w - 22, y(v), fill=GRID)
            self.create_text(31, y(v), text=f"{v / 1000:.3f}", fill=MUTED)
        step = next(n for n in (10, 20, 50, 100, 200, 500) if n * (w - 82) / (b - a) >= 68)
        for i in range(a + (-a) % step, b + 1, step):
            self.create_line(x(i), 42, x(i), h - 34, fill=GRID)
            self.create_text(x(i), h - 16, text=f"{(i - 200) / 10:g}", fill=MUTED)
        self.create_text(30, 22, text="V", fill=MUTED)
        self.create_text(28, h - 16, text="ms", fill=MUTED)
        if a <= 200 <= b:
            self.create_line(x(200), 38, x(200), h - 34, fill=ORANGE)
        self.create_line(60, y(t.limit), w - 22, y(t.limit), fill=ORANGE, dash=(6, 4))
        for k in reversed(range(len(visible[0]))):
            points = [(x(i), y(t.rows[i][k])) for i in range(a, b + 1)]
            self.create_line(*points, fill=(MINT, BLUE)[k], width=2, tags=f"ch{k + 1}")
            i = min(range(a, b + 1), key=lambda n: t.rows[n][k])
            u, v = points[i - a]
            self.create_oval(u - 3, v - 3, u + 3, v + 3, fill=(MINT, BLUE)[k], outline=BG)
        if self.mark is not None and a <= self.mark <= b:
            self.create_line(x(self.mark), 38, x(self.mark), h - 34, fill=FG, dash=(3, 3))
        self.create_text(
            w / 2, 21, text="滚轮缩放   ·   右键拖动平移   ·   单击设置或清除参考点", fill=MUTED, tags="hint"
        )

    def hover(self, event):
        if not self.wave:
            return
        self.delete("cursor")
        a, b = self.bounds
        i = self.index(event.x)
        x = 60 + (i - a) * (self.winfo_width() - 82) / (b - a)
        self.create_line(x, 40, x, self.winfo_height() - 34, fill=MUTED, tags="cursor")
        values = [f"{(i - 200) / 10:+.1f} ms"]
        values.extend(f"CH{k + 1} {v / 1000:.3f} V" for k, v in enumerate(self.wave.rows[i]))
        if self.mark is not None:
            deltas = [f"Δt {(i - self.mark) / 10:+.1f} ms"]
            deltas.extend(
                f"ΔCH{k + 1} {(v - self.wave.rows[self.mark][k]) / 1000:+.3f} V"
                for k, v in enumerate(self.wave.rows[i])
            )
            values = ["    ".join(values) + "\n" + "    ".join(deltas)]
        self.create_rectangle(54, 1, self.winfo_width(), 37, fill=PANEL, outline="", tags="cursor")
        self.create_text(
            self.winfo_width() / 2,
            21,
            text="    ".join(values),
            fill=FG,
            font=(FONT, -13),
            tags=("cursor", "reading"),
        )


COLUMNS = ["source", "id", "limit_mV", "time_us", "ch1_mV", "ch2_mV"]
SYNC = ["sync_edge", "lag_frames"]
SOURCES = ("UART", "UART-CH1", "UART-CH2", "SYNTHETIC")


def validate(t, pair):
    if t.source not in SOURCES or not 1 <= t.seq <= 0xFFFFFFFF:
        raise ValueError("来源或编号无效")
    if pair is not None and (not 1 <= pair[0] <= 0xFFFFFFFF or not 0 <= pair[1] < 10):
        raise ValueError("同步边沿或帧差无效")
    t.check()
    t.metrics()


@contextmanager
def exclusive(path, mode="x", **options):
    """Remove a partial output on error, never a pre-existing file."""
    created = False
    try:
        with open(path, mode, **options) as stream:
            created = True
            yield stream
    except Exception:
        if created:
            Path(path).unlink(missing_ok=True)
        raise


def write_csv(path, t, pair=None):
    validate(t, pair)
    header = COLUMNS[: 4 + len(t.rows[0])]
    with exclusive(path, encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header + (SYNC if pair else []))
        for i, row in enumerate(t.rows):
            writer.writerow([t.source, t.seq, t.limit, (i - 200) * 100, *row, *(pair or ())])


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = next(reader, [])
        tagged = header[-2:] == SYNC
        base = header[:-2] if tagged else header
        if base not in (COLUMNS, COLUMNS[:5]):
            raise ValueError("列名、通道或单位不匹配")
        samples = []
        for i, row in enumerate(reader):
            if i >= 1000 or len(row) != len(header) or row[3] != str((i - 200) * 100):
                raise ValueError(f"第 {i + 2} 行长度或时间轴异常")
            if not i:
                meta = row[:3], row[len(base) :]
            elif (row[:3], row[len(base) :]) != meta:
                raise ValueError(f"第 {i + 2} 行事件或同步信息变化")
            samples.append(tuple(map(int, row[4 : len(base)])))
    if len(samples) != 1000:
        raise ValueError("需要完整的 1000 个采样点")
    (source, seq, limit), link = meta
    cls = TriggeredTrace if source in ("UART-CH1", "UART-CH2") else Trace
    t = cls(int(seq), int(limit), samples, source)
    pair = tuple(map(int, link)) if tagged else None
    validate(t, pair)
    return t, pair


class Library:
    def __init__(self, folder):
        self.folder = folder

    def files(self):
        return sorted(self.folder.glob("*.csv"), reverse=True)

    def store(self, t, pair):
        self.folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        path = self.folder / f"{stamp}-{t.source}-{t.seq}.csv"
        write_csv(path, t, pair)
        return path

    def bundle(self, dest, paths):
        from zipfile import ZIP_DEFLATED, ZipFile

        with exclusive(dest, "xb") as stream, ZipFile(stream, "w", ZIP_DEFLATED) as z:
            for path in paths:
                try:
                    read_csv(path)
                except (ValueError, csv.Error) as exc:
                    raise ValueError(f"{path.name} · {exc}") from exc
                z.write(path, path.name)


class Console(Candidate):
    def __init__(self, root, folder=ROOT / "captures"):
        self.root = root
        root.title("PowerTrace Studio   /   R3.3")
        root.configure(bg=BG)
        root.geometry(
            f"{min(1280, root.winfo_screenwidth() - 40)}x{min(800, root.winfo_screenheight() - 90)}"
        )
        root.minsize(970, 620)
        self.library = Library(folder)
        self.session = self.count = 0
        self.link = self.pending = self.calibration = self.wizard = None
        self.q, self.dc_queue, self.inbox = queue.Queue(), queue.Queue(), queue.Queue()
        self.waiting = None
        self.pair = self.latest_wave = None
        self.files = []
        self.paths = []
        self.search = tk.StringVar()
        self.snapshot = tk.StringVar(value="连接后可查询布防、存储和停采状态")
        self.sync = tk.StringVar(value="SYNC  ·  未查询")
        self.build()
        self.refresh()
        self.refresh_history()
        self.show(demo())
        if not studio.serial:
            self.snapshot.set("离线模式 · 连接设备需要安装 pyserial 3.5")
        self.status["text"] = "合成示例   ·   摘要模式请点「读最新」取回波形。回读期间设备会暂停采样。"
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(80, self.poll)

    def build(self):
        def bar(parent, bg=BG):
            f = tk.Frame(parent, bg=bg)
            f.pack(fill="x", pady=(0, 7))
            return f

        def label(f, text, color=FG, size=14, side="left"):
            w = tk.Label(f, text=text, bg=f["bg"], fg=color, font=(FONT, -size, "bold"))
            w.pack(side=side, padx=(0, 10))
            return w

        def button(f, text, command, accent=False):
            w = tk.Button(
                f,
                text=text,
                command=command,
                relief="flat",
                bd=0,
                padx=10,
                pady=5,
                cursor="hand2",
                font=(FONT, -14, "bold"),
                bg=MINT if accent else "#20354c",
                fg=BG if accent else FG,
                activebackground=BLUE,
                activeforeground=BG,
            )
            w.pack(side="left", padx=(0, 5))
            return w

        main = tk.Frame(self.root, bg=BG)
        main.pack(fill="both", expand=True, padx=16, pady=12)
        title = bar(main)
        label(title, "PowerTrace", MINT, 23)
        label(title, "STUDIO   /   R3.3     10 kS/s", MUTED, 13)
        self.source = label(title, "", ORANGE, 15)
        self.received = label(title, "本次接收 0 帧", BLUE, 14, "right")
        ports = bar(main)
        self.port = ttk.Combobox(ports, width=9, font=(FONT, -14))
        self.port.pack(side="left", padx=(0, 6))
        button(ports, "刷新", self.refresh)
        self.connect = button(ports, "连接", self.toggle, True)
        for name, key in [("读最新", "r"), ("更早", "<"), ("摘要", "d"), ("连发", "b"), ("整帧", "l")]:
            button(ports, name, lambda k=key: self.send(k))
        button(ports, "状态快照", self.query)
        button(ports, "查同步", lambda: self.send("y"))
        button(ports, "万用表向导", self.open_meter, True)
        button(ports, "校准", self.open_calibration)
        settings = bar(main)
        label(settings, "触发", MUTED)
        for name, key in [
            ("CH1", "1"),
            ("CH2", "2"),
            ("任意路", "a"),
            ("门限 −", "-"),
            ("门限 +", "+"),
            ("查门限", "?"),
        ]:
            button(settings, name, lambda k=key: self.send(k))
        button(settings, "读稳态", self.read_dc)
        tk.Label(settings, textvariable=self.sync, bg=BG, fg=MINT, font=(FONT, -13)).pack(side="right")
        tk.Label(
            main, textvariable=self.snapshot, bg=BG, fg=MUTED, justify="left", anchor="w", font=(FONT, -13)
        ).pack(fill="x", pady=(0, 8))
        self.status = tk.Label(main, bg=BG, fg=FG, anchor="w", font=(FONT, -14), justify="left")
        self.status.pack(side="bottom", fill="x", pady=(7, 0))
        self.status.bind("<Configure>", lambda e: self.status.configure(wraplength=max(300, e.width - 12)))

        side = tk.Frame(main, bg=PANEL, width=275, padx=10, pady=10)
        side.pack(side="right", fill="y", padx=(12, 0))
        side.pack_propagate(False)
        head = bar(side, PANEL)
        self.total = label(head, "本地历史", FG, 14)
        button(head, "重新扫描", self.refresh_history)
        tk.Label(side, text="日期 / 来源 / 精确编号 #7", bg=PANEL, fg=MUTED, font=(FONT, -13)).pack(anchor="w")
        ttk.Entry(side, textvariable=self.search, font=(FONT, -14)).pack(fill="x", pady=(4, 8))
        self.search.trace_add("write", lambda *_: self.filter_history())
        actions = bar(side, PANEL)
        actions.pack_configure(side="bottom", pady=(6, 0))
        button(actions, "选中导出 ZIP", self.bundle, True)
        button(actions, "全选", lambda: self.history.select_set(0, "end"))
        tk.Label(
            side, text="Ctrl / Shift 多选   ·   双击重新载入", bg=PANEL, fg=MUTED, font=(FONT, -13)
        ).pack(side="bottom", pady=5)
        box = tk.Frame(side, bg=PANEL)
        box.pack(fill="both", expand=True)
        scroll = ttk.Scrollbar(box)
        scroll.pack(side="right", fill="y")
        self.history = tk.Listbox(
            box,
            selectmode="extended",
            exportselection=False,
            bd=0,
            highlightthickness=0,
            bg=PANEL,
            fg=FG,
            selectbackground="#265374",
            selectforeground="white",
            font=("Consolas", -14),
            yscrollcommand=scroll.set,
        )
        scroll.configure(command=self.history.yview)
        self.history.pack(fill="both", expand=True)
        self.history.bind("<<ListboxSelect>>", self.select_history)
        self.history.bind("<Double-1>", self.select_history)
        self.empty = tk.Label(box, bg=PANEL, fg=MUTED, font=(FONT, -14), justify="center")

        center = tk.Frame(main, bg=BG)
        center.pack(fill="both", expand=True)
        actions = bar(center)
        for name, width in [("示例 5 ms", 50), ("20 ms", 200), ("长跌落", 800)]:
            button(actions, name, lambda n=width: self.show(demo(1, n)))
        button(actions, "打开 CSV", self.load)
        button(actions, "存入历史", self.archive)
        button(actions, "导出 CSV", self.save, True)
        button(actions, "跟随接收", self.follow)
        self.stats = tk.Label(center, bg=BG, fg=FG, anchor="w", font=(FONT, -15, "bold"))
        self.stats.pack(fill="x", pady=(3, 8))
        nav = bar(center)
        label(nav, "CH1", MINT)
        label(nav, "CH2", BLUE)
        label(nav, "门限 / 触发", ORANGE, 13)
        for name, scale in [("全窗", 1), ("2×", 2), ("4×", 4), ("8×", 8), ("16×", 16)]:
            button(nav, name, lambda f=scale: self.graph.zoom(f))
        self.info = tk.Label(center, bg=BG, fg=MUTED, anchor="w", font=(FONT, -13))
        self.info.pack(side="bottom", fill="x", pady=(6, 0))
        self.graph = Scope(center)
        self.graph.pack(fill="both", expand=True)

    def refresh(self):
        current = self.port.get()
        ports = list(studio.comports()) if studio.serial else []
        self.port["values"] = [p.device for p in ports]
        if self.link or (current and current in self.port["values"]):
            return
        matches = [p.device for p in ports if p.vid == 0x1A86 and "CH340" in p.description]
        self.port.set(matches[0] if len(matches) == 1 else "")

    def refresh_history(self):
        self.files = self.library.files()
        self.filter_history()

    def filter_history(self):
        selected = {self.paths[i] for i in self.history.curselection()}
        query = self.search.get().casefold().strip()
        if query.startswith("#") and query[1:].isdigit():
            self.paths = [p for p in self.files if p.stem.endswith("-" + query[1:])]
        else:
            self.paths = [p for p in self.files if query in p.stem.casefold()]
        self.history.delete(0, "end")
        for path in self.paths:
            parts = path.stem.split("-")
            if len(parts) >= 4 and len(parts[0]) == 8 and parts[0].isdigit():
                day, clock, micro = parts[:3]
                text = f"{day[4:6]}/{day[6:]} {clock[:2]}:{clock[2:4]}:{clock[4:]}"
                text += f".{micro[:3]} #{parts[-1]}"
            else:
                text = path.stem
            self.history.insert("end", text)
            if path in selected:
                self.history.selection_set(self.history.size() - 1)
        if self.paths:
            self.empty.place_forget()
        else:
            self.empty["text"] = (
                "没有匹配的记录" if query else "还没有波形\n\n收到整帧后自动保存\n也可点击「存入历史」"
            )
            self.empty.place(relx=0.46, rely=0.46, anchor="center")
        self.total["text"] = f"历史 {len(self.paths)}/{len(self.files)}"

    def select_history(self, event=None):
        indices = self.history.curselection()
        if len(indices) == 1:
            self.open_file(self.paths[indices[0]])

    def open_file(self, path):
        try:
            t, pair = read_csv(path)
        except (OSError, ValueError, csv.Error) as exc:
            self.status["text"] = f"未载入 {path.name}，保留原波形 · {exc}"
            return
        self.show(t, pair, path.name)
        self.status["text"] = f"本地文件  {path.name}"

    def load(self):
        path = filedialog.askopenfilename(filetypes=[("PowerTrace CSV", "*.csv")])
        if path:
            self.history.selection_clear(0, "end")
            self.open_file(Path(path))

    def archive(self):
        try:
            path = self.library.store(self.item, self.pair)
        except (OSError, ValueError) as exc:
            self.status["text"] = f"存入失败 · {exc}"
            return
        self.refresh_history()
        self.status["text"] = f"已另存到历史  {path.name}"

    def follow(self):
        self.history.selection_clear(0, "end")
        if self.latest_wave:
            self.show(*self.latest_wave)
        self.status["text"] = "新接收的完整波形将自动显示"

    def save(self):
        t, pair = self.item, self.pair
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            confirmoverwrite=False,
            initialfile=f"{t.source}-{t.seq}.csv",
            filetypes=[("CSV", "*.csv")],
        )
        if path:
            self.export(Path(path), lambda: write_csv(path, t, pair))

    def bundle(self):
        paths = [self.paths[i] for i in self.history.curselection()]
        if not paths:
            self.status["text"] = "请在右侧选择要导出的本地记录"
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".zip",
            confirmoverwrite=False,
            initialfile="PowerTrace-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".zip",
            filetypes=[("ZIP", "*.zip")],
        )
        if path:
            self.export(Path(path), lambda: self.library.bundle(path, paths))

    def export(self, path, action):
        try:
            action()
        except FileExistsError:
            self.status["text"] = "文件已存在，未覆盖。请另选文件名。"
        except (OSError, ValueError, csv.Error) as exc:
            self.status["text"] = f"导出失败 · {exc}"
        else:
            self.status["text"] = f"已导出 {path}"
            if path.parent == self.library.folder and path.suffix.lower() == ".csv":
                self.refresh_history()

    def show(self, t, pair=None, name=""):
        validate(t, pair)
        self.item, self.pair = t, pair
        if not name:
            self.history.selection_clear(0, "end")
        source = "导入文件" if name else "串口记录"
        if t.source == "SYNTHETIC":
            source = "合成示例"
        self.source["text"] = f"{source}   #{t.seq}   ·   {t.source}"
        mins, ms, clipped = t.metrics()
        trigger = t.source[-3:] if t.source.startswith("UART-") else "CH1"
        values = "     ".join(f"CH{k + 1} 最低 {m / 1000:.3f} V" for k, m in enumerate(mins))
        self.stats["text"] = (
            f"{values}     {trigger} 跌落 {'≥' if clipped else ''}{ms:.1f} ms     门限 {t.limit / 1000:.3f} V"
        )
        info = f"同步边沿 #{pair[0]}  ·  帧差 {pair[1]}" if pair else "无配对信息"
        if t.source == "UART":
            info += "  ·  旧记录按 CH1 统计"
        self.info["text"] = f"{info}    ·    触发后最低值    ·    1000 点 / 通道    ·    原始 mV"
        self.graph.display(t)

    def toggle(self):
        self.flush_wave()
        self.latest_wave = None
        self.sync.set("SYNC  ·  未查询")
        super().toggle()
        self.port.configure(state="disabled" if self.link else "normal")
        self.snapshot.set("连接后可查询布防、存储和停采状态")

    def send(self, cmd):
        if cmd == "y" and self.link and not self.pending:
            self.sync.set("SYNC  ·  查询中")
            self.request("command", "y", "y")
        else:
            super().send(cmd)

    def reader(self, link, session):
        # Use the released PT1/TRIG decoder and its separate command reply queue.
        queues = SimpleNamespace(q=self.inbox, dc_queue=self.dc_queue)
        Candidate.reader(queues, link, session)

    def flush_wave(self, pair=None):
        if self.waiting is None:
            return
        t, _ = self.waiting
        self.waiting = None
        self.count += 1
        self.received["text"] = f"本次接收 {self.count} 帧"
        self.latest_wave = t, pair
        pinned = bool(self.history.curselection())
        if not pinned:
            self.show(t, pair)
        try:
            path = self.library.store(t, pair)
            self.files.insert(0, path)
            self.filter_history()
            hint = "  ·  保持历史选择，点击「跟随接收」查看新帧" if pinned else ""
            self.status["text"] = f"已保存  {path.name}{hint}"
        except (OSError, ValueError) as exc:
            self.show(t, pair)
            self.status["text"] = f"未能自动保存，请手动导出 · {exc}"

    def handle(self, msg):
        if isinstance(msg, str) and msg.startswith("PAIR,"):
            try:
                _, seq, edge, lag = msg.split(",")
                pair = int(edge), int(lag)
                if not 0 < int(seq) <= 0xFFFFFFFF or not 1 <= pair[0] <= 0xFFFFFFFF or not 0 <= pair[1] < 10:
                    raise ValueError
                if self.waiting:
                    if int(seq) != self.waiting[0].seq:
                        raise ValueError
                    self.flush_wave(pair)
                else:
                    self.status["text"] = (
                        f"配对摘要 #{seq}  ·  边沿 {edge}  ·  帧差 {lag}，读最新可取完整波形"
                    )
            except ValueError:
                self.flush_wave()
                self.status["text"] = "配对信息不匹配，未写入波形"
            return
        self.flush_wave()
        if isinstance(msg, Trace):
            if msg.seq > 0xFFFFFFFF:
                self.status["text"] = "事件编号超出范围，已丢弃"
                return
            self.waiting = msg, monotonic()
        elif isinstance(msg, Exception):
            if self.link:
                self.toggle()
            self.status["text"] = f"串口断开 · {msg}"
        elif msg.startswith("SYNC,"):
            if self.pending and self.pending[2] == "y":
                self.pending = None
            try:
                level, seen, stopped, paired, event, edge, lag = map(int, msg.split(",")[1:])
                if (
                    level not in (0, 1)
                    or not 0 <= lag < 10
                    or not all(0 <= x <= 0xFFFFFFFF for x in (seen, stopped, paired, event, edge))
                ):
                    raise ValueError
                self.sync.set(f"SYNC  边沿 {seen}  ·  停采 {stopped}  ·  配对 {paired}")
                self.status["text"] = f"同步电平 {level}   上次事件 #{event}   配对边沿 {edge}   帧差 {lag}"
            except ValueError:
                self.sync.set("同步回复异常")
        else:
            self.status["text"] = msg

    def poll(self):
        while not self.inbox.empty():
            session, msg = self.inbox.get()
            if session == self.session:
                self.handle(msg)
        if self.waiting and monotonic() - self.waiting[1] >= 0.45:
            self.flush_wave()
        if self.pending and self.pending[2] == "y" and monotonic() > self.pending[1]:
            self.sync.set("同步查询超时")
        super().poll()

    def close(self):
        self.flush_wave()
        super().close()


if __name__ == "__main__":
    window = tk.Tk()
    Console(window)
    window.mainloop()
