"""Offline public-interface checks. No COM port is opened."""

import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace

from r3 import Scope, demo


class Cases(unittest.TestCase):
    def test_scope(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        plot = Scope(root)
        plot.winfo_width = lambda: 740
        plot.winfo_height = lambda: 320
        wave = demo(width=3)
        plot.display(wave)
        self.assertEqual(plot.bounds, (0, 999))
        self.assertEqual(len(plot.coords("ch1")), 2000)
        plot.zoom(4)
        self.assertTrue(plot.bounds[0] <= 200 and 203 <= plot.bounds[1])
        xy = plot.coords("ch1")
        x = xy[2 * (202 - plot.bounds[0])]
        plot.hover(SimpleNamespace(x=x))
        self.assertIn("+0.2 ms", plot.itemcget("reading", "text"))
        self.assertIn(f"{wave.rows[202][0] / 1000:.3f}", plot.itemcget("reading", "text"))
        plot.zoom(1)
        self.assertEqual(plot.bounds, (0, 999))

    def test_wheel_keeps_sample_under_cursor(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        plot = Scope(root)
        plot.winfo_width = lambda: 1081
        plot.winfo_height = lambda: 320
        plot.display(demo(width=3))
        pointer = SimpleNamespace(x=262, delta=120)
        self.assertEqual(plot.index(pointer.x), 202)
        for pointer.delta in (120, 120, 120, 120, 120, -120, -120, -120, -120):
            plot.wheel(pointer)
            self.assertEqual(plot.index(pointer.x), 202)
        self.assertEqual(plot.bounds, (0, 999))

    def test_csv(self):
        from r3 import TriggeredTrace, read_csv, write_csv

        t = demo(3, 200)
        wave = TriggeredTrace(3, 4500, [r[::-1] for r in t.rows], "UART-CH2")
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "a.csv"
            write_csv(f, wave, (81, 2))
            with self.assertRaises(FileExistsError):
                write_csv(f, t)
            restored, pair = read_csv(f)
            self.assertEqual(pair, (81, 2))
            self.assertEqual(restored.metrics()[1], 20)
            self.assertEqual(restored.rows, wave.rows)
            original = f.read_text(encoding="utf-8-sig")
            for bad in (
                original.replace("ch2_mV", "ch1_mV"),
                original.replace("-20000", "-20100", 1),
                original.replace(",81,2", ",82,2", 1),
                original[:100],
                "",
            ):
                f.write_text(bad, encoding="utf8")
                with self.assertRaises(ValueError):
                    read_csv(f)
            t.write(f)
            self.assertEqual(read_csv(f), (t, None))

    def test_history(self):
        from zipfile import ZipFile

        from r3 import Library, read_csv

        with tempfile.TemporaryDirectory() as d:
            h = Library(Path(d))
            one = h.store(demo(7, 50), None)
            two = h.store(demo(7, 200), None)
            self.assertNotEqual(one, two)
            self.assertEqual(set(Library(Path(d)).files()), {one, two})
            self.assertEqual(read_csv(one)[0].metrics()[1], 5)
            out = Path(d) / "batch.zip"
            h.bundle(out, [one, two])
            with ZipFile(out) as z:
                self.assertEqual(len(z.namelist()), 2)
                self.assertEqual(z.read(one.name), one.read_bytes())
            with self.assertRaises(FileExistsError):
                h.bundle(out, [one])
            bad = Path(d) / "bad.csv"
            bad.write_text("bad")
            with self.assertRaises(ValueError):
                h.bundle(bad.with_suffix(".zip"), [one, bad])
            self.assertFalse(bad.with_suffix(".zip").exists())

    def test_batch_100(self):
        from zipfile import ZipFile

        from r3 import Console, Library, read_csv

        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            library = Library(folder)
            for width in (50, 200):
                for seq in range(1, 51):
                    library.store(demo(seq, width), (seq, 1))
            app = Console(root, folder)
            self.assertEqual(app.history.size(), 100)
            app.search.set("#7")
            self.assertEqual(app.history.size(), 2)
            self.assertEqual({read_csv(p)[0].metrics()[1] for p in app.paths}, {5.0, 20.0})
            app.search.set("")
            output = folder / "all.zip"
            app.library.bundle(output, app.paths)
            with ZipFile(output) as archive:
                self.assertEqual(len(archive.namelist()), 100)
                self.assertIsNone(archive.testzip())
                for path in app.paths:
                    self.assertEqual(archive.read(path.name), path.read_bytes())
                    wave, pair = read_csv(path)
                    self.assertEqual(wave.source, "SYNTHETIC")
                    self.assertEqual(pair, (wave.seq, 1))

    def test_bad_record_in_batch(self):
        from r3 import Console

        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            app = Console(root, folder)
            good = app.library.store(demo(1), None)
            broken = folder / "truncated-2.csv"
            broken.write_bytes(b'\n'.join(good.read_bytes().splitlines()[:3]))
            output = folder / "selected.zip"
            app.export(output, lambda: app.library.bundle(output, [good, broken]))
            self.assertFalse(output.exists())
            self.assertIn(broken.name, app.status["text"])
            self.assertIn("1000", app.status["text"])

    def test_console(self):
        from r3 import Console, read_csv

        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        with tempfile.TemporaryDirectory() as d:
            app = Console(root, Path(d))
            wave = demo(27, 50)
            lines = ["TRIG,27,1", "PT1,27,2,4500,10000,200,1000"]
            lines.extend(f"{x},{y}" for x, y in wave.rows)
            lines.append("END," + str(sum(map(sum, wave.rows))))

            class Port:
                def __init__(self, words):
                    self.chunks = iter(words)
                    self.is_open = True
                    self.sent = []

                def read_until(self, *args):
                    w = next(self.chunks, None)
                    if w is None:
                        raise OSError("拔线")
                    return w

                def write(self, b):
                    self.sent.append(b)
                    return len(b)

                def close(self):
                    self.is_open = False

            data = [(l + "\n").encode() for l in lines]
            port = Port(
                [
                    b"SYNC,1,103,0,0,0,0,0\n",
                    *data,
                    b"PAIR,27,",
                    b"42,2\n",
                    *data,
                    b"PAIR,99,30,1\n",
                    *data[:-1],
                    b"CORRUPT,0\n",
                ]
            )
            app.link = port
            app.send("r")
            self.assertEqual(port.sent, [b"r"])
            app.reader(port, app.session)
            app.poll()
            self.assertIsNone(app.link)
            self.assertIsNone(app.pending)
            self.assertEqual(app.count, 2)
            self.assertEqual(app.history.size(), 2)
            files = app.library.files()
            self.assertEqual(len(files), 2)
            self.assertEqual(read_csv(files[1])[1], (42, 2))
            self.assertIsNone(read_csv(files[0])[1])
            app.history.selection_clear(0, "end")
            app.history.selection_set(1)
            app.select_history()
            self.assertEqual(app.pair, (42, 2))
            self.assertEqual(app.item.rows, wave.rows)
            app.search.set("missing")
            self.assertEqual(app.history.size(), 0)
            app.search.set("27")
            self.assertEqual(app.history.size(), 2)

    def test_firmware(self):
        import shutil
        import subprocess

        from r3 import ROOT, Console, read_csv

        if not shutil.which("gcc"):
            self.skipTest("GCC required for the firmware fixture")
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            source = ROOT / "RevF-R3-Sync/tests"
            base = ROOT / "RevC/STM32"
            flags = ["gcc", "-std=c11", "-Wall", "-Wextra", "-Werror"]
            subprocess.run(
                [
                    *flags,
                    "-I",
                    source / "source",
                    "-I",
                    base / "FaultBoxC/App",
                    "-c",
                    source / "source.c",
                    "-o",
                    "source.o",
                ],
                cwd=d,
                check=True,
            )
            exe = folder / "replay.exe"
            subprocess.run(
                [
                    *flags,
                    "-I",
                    source / "receiver",
                    "-I",
                    base / "PowerTraceC/App",
                    ROOT / "studio/replay_r3.c",
                    "source.o",
                    "-o",
                    exe,
                ],
                cwd=d,
                check=True,
            )
            subprocess.run([exe], cwd=d, check=True)
            root = tk.Tk()
            root.withdraw()
            self.addCleanup(root.destroy)
            ui = Console(root, folder)

            class Replay:
                is_open = True

                def read_until(self, sep, size):
                    data = f.readline(size)
                    self.is_open = bool(data)
                    return data

            with (folder / "wire.txt").open("rb") as f:
                ui.reader(Replay(), 0)
            ui.poll()
            records = [read_csv(p) for p in ui.library.files()]
            self.assertEqual([(t.seq, pair) for t, pair in records], [(1, (1, 1)), (2, (2, 2)), (3, None)])
            self.assertEqual(records[0][0].metrics()[1], 5)
            self.assertEqual(records[1][0].metrics()[1], 20)
            self.assertEqual(records[1][0].source, "UART-CH2")

    def test_history_by_id(self):
        from r3 import Console, Library

        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        with tempfile.TemporaryDirectory() as d:
            library = Library(Path(d))
            first = library.store(demo(7, 50), None)
            second = library.store(demo(7, 200), None)
            library.store(demo(70), None)
            library.store(demo(17), None)
            app = Console(root, Path(d))
            app.search.set("#7")
            self.assertEqual(set(app.paths), {first, second})
            app.search.set("#70")
            self.assertEqual(app.history.size(), 1)
            app.search.set("synthetic")
            self.assertEqual(app.history.size(), 4)

    def test_persistent_selection(self):
        from r3 import Console, read_csv

        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        with tempfile.TemporaryDirectory() as d:
            app = Console(root, Path(d))
            app.archive()
            self.assertEqual(app.history.size(), 1)
            app.history.selection_set(0)
            app.select_history()
            path = app.paths[0]
            app.handle(demo(22, 200))
            app.handle("PAIR,22,5,3")
            self.assertEqual(app.paths[app.history.curselection()[0]], path)
            self.assertEqual(app.item.seq, 1)
            app.follow()
            self.assertEqual(app.item.seq, 22)
            self.assertEqual(app.pair, (5, 3))
            self.assertEqual(read_csv(path)[0].source, "SYNTHETIC")
            app.handle("SYNC,1,103,0,0,0,0,0")
            self.assertIn("103", app.sync.get())
            app.handle("SYNC,1,-1,0,0,0,0,0")
            self.assertIn("异常", app.sync.get())

    def test_sync_log(self):
        from r3 import ROOT, Console

        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        with tempfile.TemporaryDirectory() as d:
            app = Console(root, Path(d))
            log = ROOT / "docs/bench-r33/sync-02/keys.txt"

            class Lines:
                is_open = True

                def read_until(self, *args):
                    row = next(rows, "")
                    self.is_open = bool(row)
                    return row.partition(" -> ")[2].encode()

            rows = iter(log.read_text(encoding="utf8").splitlines(keepends=True))
            app.reader(Lines(), app.session)
            app.poll()
            self.assertIn("边沿 103", app.sync.get())
            self.assertIn("配对 0", app.sync.get())
            self.assertEqual(app.library.files(), [])
            self.assertEqual(app.count, 0)

    def test_reference(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        plot = Scope(root)
        plot.winfo_width = lambda: 1080
        plot.winfo_height = lambda: 400
        t = demo(width=800)
        plot.display(t)
        pts = plot.coords("ch1")
        plot.pin(SimpleNamespace(x=pts[398]))
        plot.hover(SimpleNamespace(x=pts[400]))
        label = plot.itemcget("reading", "text")
        self.assertIn("Δt +0.1 ms", label)
        self.assertIn(f"ΔCH1 {(t.rows[200][0] - t.rows[199][0]) / 1000:+.3f} V", label)
        self.assertEqual(t.metrics()[1:], (80.0, True))
        plot.display(demo(channels=1))
        self.assertFalse(plot.coords("ch2"))


if __name__ == "__main__":
    unittest.main()
