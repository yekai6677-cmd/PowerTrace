import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'studio'))
from trace import demo,Trace,Decoder

class StudioTests(unittest.TestCase):
    def test_csv(self):
        with tempfile.TemporaryDirectory() as d:
            for n in (1,2):
                for width in (50,200,800):
                    p=Path(d)/'demo.csv'
                    a=demo(7,width,n)
                    a.write(p)
                    t=Trace.read(p)
                    self.assertEqual(t,a)
                    mins,ms,clip=t.metrics()
                    self.assertEqual(ms,width/10)
                    self.assertEqual(clip,width==800)
                    self.assertEqual(mins[0],3324 if width==200 else 4169)
                    self.assertEqual(len(mins),n)
    def test_frames(self):
        d=Decoder()
        for seq in range(1,101):
            n=1+seq%2
            a=demo(seq,50 if seq%3 else 200,n)
            self.assertIsNone(d.line(f'PT1,{seq},{n},4500,10000,200,1000'))
            for r in a.rows:d.line(','.join(map(str,r)))
            b=d.line('END,'+str(sum(map(sum,a.rows))))
            self.assertEqual(b.metrics(),a.metrics())
            self.assertEqual(b.seq,seq)
    def test_reject(self):
        d=Decoder()
        for end in ['END,3','END,1','CORRUPT,3']:
            d.line('PT1,7,1,4500,10000,200,1000')
            d.line('3')
            with self.assertRaises(ValueError):d.line(end)
        with self.assertRaises(ValueError):d.line('PT1,7,3,4500,10000,200,1000')
    def test_gui(self):
        from studio import tk,Studio
        try:r=tk.Tk()
        except tk.TclError:self.skipTest('No graphical display')
        r.withdraw()
        try:
            app=Studio(r)
            app.graph.winfo_width=lambda:930
            app.graph.winfo_height=lambda:430
            app.show(demo(3,200))
            self.assertIn('20.0 ms',app.stats['text'])
            self.assertGreater(len(app.graph.find_all()),30)
        finally:r.destroy()
if __name__=='__main__':unittest.main()
