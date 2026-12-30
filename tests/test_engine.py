import tempfile, unittest, subprocess, hashlib
from pathlib import Path
from engine import Project, Clip, History, Renderer, probe, ClipError

class EngineTests(unittest.TestCase):
    def test_history_split_persistence(self):
        p=Project([Clip('a.mp4',0,3)]); h=History(); h.record(p); p.split(0,1)
        self.assertEqual([c.end-c.start for c in p.clips],[1,2]); self.assertEqual(p.duration,3)
        p=h.undo(p); self.assertEqual(len(p.clips),1); p=h.redo(p); self.assertEqual(len(p.clips),2)
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'project.json'; p.save(f); self.assertEqual(Project.loads(f.read_text()).dumps(),p.dumps())
    def test_invalid_values(self):
        for c in [Clip('a',2,1),Clip('a',0,float('nan')),Clip('a',0,1,4)]:
            with self.assertRaises(ClipError): c.validate()
        with self.assertRaises(ClipError): Project.loads('{"version":2,"clips":[]}')
    def test_real_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp); a=d/'source a.mp4'; b=d/'source b.mp4'; out=d/'export.mp4'
            for f,color,audio in [(a,'red',True),(b,'blue',False)]:
                cmd=['ffmpeg','-v','error','-f','lavfi','-i',f'color=c={color}:s=320x240:r=30:d=2']
                if audio:cmd+=['-f','lavfi','-i','sine=frequency=440:duration=2','-c:a','aac']
                subprocess.run(cmd+['-c:v','libx264','-threads','2','-pix_fmt','yuv420p',str(f)],check=True)
            hash_before=hashlib.sha256(a.read_bytes()).hexdigest(); p=Project(); p.add(a); p.add(b); p.clips[0].start=.5; p.clips[0].end=1.5; p.clips[1].end=1.0; p.clips[0].volume=.5
            Renderer().export(p,out,640,360); m=probe(out); self.assertTrue(m['audio']); self.assertEqual((m['width'],m['height']),(640,360)); self.assertAlmostEqual(m['duration'],2,delta=.15)
            subprocess.run(['ffmpeg','-v','error','-i',str(out),'-f','null','-'],check=True)
            self.assertEqual(hash_before,hashlib.sha256(a.read_bytes()).hexdigest())
            with self.assertRaises(ClipError):Renderer().export(p,out,640,360)
            r=Renderer(); r.cancel(); cancelled=d/'cancel.mp4'
            with self.assertRaises(RuntimeError):r.export(p,cancelled,640,360)
            self.assertFalse(cancelled.exists())
if __name__=='__main__':unittest.main()
