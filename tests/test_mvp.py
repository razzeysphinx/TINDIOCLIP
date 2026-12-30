import tempfile, unittest, subprocess
from pathlib import Path
from engine import Clip, Project, Renderer, ClipError, probe
from scene_templates import TitleScene

class MvpTests(unittest.TestCase):
    def test_legacy_and_split(self):
        p=Project.loads('{"version":1,"clips":[{"path":"a","start":0,"end":3}]}')
        c=p.clips[0]; c.brightness=.2; c.fade_in=.3; c.fade_out=.4
        with self.assertRaises(ClipError): p.split(0,.2)
        p.split(0,1)
        self.assertEqual([(x.fade_in,x.fade_out,x.brightness) for x in p.clips],[(.3,0,.2),(0,.4,.2)])
        self.assertEqual(Project.loads(p.dumps()).dumps(),p.dumps())
        for c in (Clip('a',0,1,brightness=2),Clip('a',0,1,fade_in=.8,fade_out=.8),Clip('a',False,1)):
            with self.assertRaises(ClipError): c.validate()

    def test_effects_and_relink_real_export(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t); a=d/'a.mp4'; b=d/'b.mp4'; out=d/'out.mp4'
            for f,duration in ((a,2),(b,1)):
                subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',f'color=red:s=160x120:r=30:d={duration}','-c:v','libx264','-threads','1',str(f)],check=True)
            p=Project(); p.add(a); p.clips[0].fade_in=.3; p.clips[0].fade_out=.3; p.clips[0].saturation=0
            with self.assertRaises(ClipError): p.relink(str(a),b)
            self.assertEqual(p.clips[0].path,str(a))
            p.clips[0].end=1; p.relink(str(a),b)
            Renderer().export(p,out,640,360)
            self.assertAlmostEqual(probe(out)['duration'],1,delta=.1)
            def pixel(t):
                return subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(out),'-frames:v','1','-vf','crop=2:2:320:180','-pix_fmt','rgb24','-f','rawvideo','-threads','1','-'])[:3]
            start,mid=pixel(0),pixel(.5)
            self.assertLess(max(start),15); self.assertGreater(min(mid),40); self.assertLess(max(mid)-min(mid),5)

    def test_safe_template(self):
        s=TitleScene('<script>alert(1)</script>',duration=3)
        with tempfile.TemporaryDirectory() as t:
            d=s.export(Path(t)/'scene'); html=(d/'index.html').read_text()
            self.assertIn('&lt;script&gt;',html); self.assertNotIn('<script>',html)
            self.assertIn('data-duration="3"',html); self.assertIn('data-no-timeline',html)
            with self.assertRaises(FileExistsError): s.export(d)
        for s in (TitleScene(''),TitleScene('x',background='url(evil)'),TitleScene('x',duration=float('nan'))):
            with self.assertRaises(ValueError): s.html()
