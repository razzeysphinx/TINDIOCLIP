"""Versioned, non-destructive local timeline and FFmpeg renderer."""
from __future__ import annotations
import json, math, os, subprocess, tempfile, threading, uuid
from pathlib import Path
from dataclasses import dataclass, asdict, field

class ClipError(ValueError): pass

def run(args):
    p = subprocess.run(args, capture_output=True, text=True, timeout=30)
    if p.returncode: raise RuntimeError(p.stderr[-4000:])
    return p.stdout

def probe(path):
    p=Path(path).resolve(strict=True)
    info=json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(p)]))
    streams=info.get('streams',[])
    v=next((s for s in streams if s['codec_type']=='video' and not s.get('disposition',{}).get('attached_pic')),None)
    if not v: raise ClipError('A video stream is required')
    duration=float(v.get('duration') or info.get('format',{}).get('duration') or 0)
    if not math.isfinite(duration) or duration<=0: raise ClipError('Unknown or invalid duration')
    return {'path':str(p),'duration':duration,'video_index':v['index'],'audio':any(s['codec_type']=='audio' for s in streams),'width':v['width'],'height':v['height']}

@dataclass
class Clip:
    path: str
    start: float
    end: float
    volume: float=1.0
    id: str=field(default_factory=lambda:uuid.uuid4().hex)
    brightness: float=0.0
    saturation: float=1.0
    fade_in: float=0.0
    fade_out: float=0.0
    def validate(self):
        if not isinstance(self.path,str) or not self.path or not isinstance(self.id,str): raise ClipError('Invalid clip identity')
        if not all(type(v) in (int,float) and math.isfinite(v) for v in (self.start,self.end,self.volume,self.brightness,self.saturation,self.fade_in,self.fade_out)): raise ClipError('Invalid number')
        if self.start<0 or self.end-self.start<0.05 or not 0<=self.volume<=2: raise ClipError('Invalid trim or volume')
        if not -1<=self.brightness<=1 or not 0<=self.saturation<=3: raise ClipError('Invalid color adjustment')
        if min(self.fade_in,self.fade_out)<0 or self.fade_in+self.fade_out>self.end-self.start+1e-9: raise ClipError('Fades exceed clip duration')

@dataclass
class Project:
    clips: list[Clip]=field(default_factory=list)
    name: str='Untitled'
    version: int=1
    def dumps(self):
        return json.dumps(asdict(self),indent=2,allow_nan=False)
    @classmethod
    def loads(cls,s):
        data=json.loads(s)
        if not isinstance(data,dict) or type(data.get('version')) is not int or data.get('version')!=1 or not isinstance(data.get('clips'),list): raise ClipError('Unsupported project format')
        p=cls([Clip(**c) for c in data['clips']],data.get('name','Untitled'))
        for c in p.clips: c.validate()
        if len({c.id for c in p.clips})!=len(p.clips): raise ClipError('Duplicate clip identity')
        return p
    def save(self,path):
        path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
        fd,name=tempfile.mkstemp(dir=path.parent,suffix='.tmp')
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as f: f.write(self.dumps()); f.flush(); os.fsync(f.fileno())
            os.replace(name,path)
        finally:
            if os.path.exists(name): os.unlink(name)
    def add(self,path):
        m=probe(path); self.clips.append(Clip(m['path'],0,m['duration']))
    def split(self,i,at):
        c=self.clips[i]
        if not c.start+0.05<=at<=c.end-0.05: raise ClipError('Split must be within clip')
        if at<c.start+c.fade_in or at>c.end-c.fade_out: raise ClipError('Split inside a fade is not supported')
        new=Clip(c.path,at,c.end,c.volume,brightness=c.brightness,saturation=c.saturation,fade_out=c.fade_out)
        c.end=at; c.fade_out=0; self.clips.insert(i+1,new)
    def relink(self, old_path, new_path):
        matching=[c for c in self.clips if c.path==old_path]
        if not matching: raise ClipError('Media is not in the project')
        m=probe(new_path)
        if any(c.end>m['duration']+0.03 for c in matching): raise ClipError('Replacement media is too short')
        for c in matching: c.path=m['path']
    @property
    def duration(self): return sum(c.end-c.start for c in self.clips)

class History:
    def __init__(self): self.past=[]; self.future=[]
    def record(self,p): self.past.append(p.dumps()); self.past=self.past[-100:]; self.future.clear()
    def undo(self,p):
        if not self.past: return p
        self.future.append(p.dumps()); return Project.loads(self.past.pop())
    def redo(self,p):
        if not self.future: return p
        self.past.append(p.dumps()); return Project.loads(self.future.pop())

class Renderer:
    def __init__(self): self.cancelled=threading.Event(); self.process=None; self.lock=threading.Lock()
    def cancel(self):
        self.cancelled.set()
        with self.lock:
            if self.process and self.process.poll() is None: self.process.terminate()
    def _run(self,args):
        if self.cancelled.is_set(): raise RuntimeError('Render cancelled')
        with tempfile.TemporaryFile() as err:
            with self.lock:
                if self.cancelled.is_set(): raise RuntimeError('Render cancelled')
                self.process=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=err)
                p=self.process
            try: code=p.wait()
            finally:
                with self.lock: self.process=None
            if self.cancelled.is_set(): raise RuntimeError('Render cancelled')
            if code: err.seek(0); raise RuntimeError(err.read().decode(errors='replace')[-4000:])
    def export(self,project,output,width=1920,height=1080,fps=30,progress=lambda *_:None):
        project=Project.loads(project.dumps())
        if not project.clips: raise ClipError('Add a video first')
        if (width,height) not in [(640,360),(1280,720),(1920,1080),(1080,1920)]: raise ClipError('Unsupported resolution')
        if fps not in (24,25,30,60): raise ClipError('Unsupported FPS')
        out=Path(output).resolve()
        if out.suffix.lower()!='.mp4': raise ClipError('Output must be MP4')
        if out.exists(): raise ClipError('Output already exists; choose a new filename')
        for c in project.clips:
            c.validate()
            if Path(c.path).resolve()==out: raise ClipError('Cannot overwrite source')
        out.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='tindioclip-',dir=out.parent) as temp:
            temp=Path(temp); count=len(project.clips)
            for i,c in enumerate(project.clips):
                m=probe(c.path); duration=c.end-c.start
                if c.end>m['duration']+0.03: raise ClipError('Trim exceeds source length')
                progress(i,count+1,f'Normalizing clip {i+1}/{count}')
                args=['ffmpeg','-nostdin','-v','error','-y','-ss',str(c.start),'-i',m['path']]
                if not m['audio']: args+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
                af=f'volume={c.volume},aresample=48000,apad'
                vf=f'scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},format=yuv420p,eq=brightness={c.brightness}:saturation={c.saturation}'
                for direction, length, start in [('in',c.fade_in,0),('out',c.fade_out,duration-c.fade_out)]:
                    if length:
                        vf+=f',fade=t={direction}:st={start}:d={length}'
                        af+=f',afade=t={direction}:st={start}:d={length}'
                args+=['-map',f"0:{m['video_index']}",'-map','0:a:0' if m['audio'] else '1:a:0','-t',str(duration),'-vf',vf,'-af',af,'-c:v','libx264','-preset','veryfast','-threads','2','-filter_threads','1','-crf','20','-c:a','aac','-ar','48000','-ac','2',str(temp/f'{i:05}.mp4')]
                self._run(args)
            (temp/'list.txt').write_text(''.join(f"file '{i:05}.mp4'\n" for i in range(count)),encoding='utf-8')
            progress(count,count+1,'Joining clips')
            rendered=temp/'result.mp4'
            self._run(['ffmpeg','-nostdin','-v','error','-f','concat','-safe','1','-i',str(temp/'list.txt'),'-c','copy','-movflags','+faststart',str(rendered)])
            if self.cancelled.is_set(): raise RuntimeError('Render cancelled')
            probe(rendered)
            # Reserve name atomically to avoid accidental overwrite.
            with out.open('xb'): pass
            try: os.replace(rendered,out)
            except BaseException: out.unlink(missing_ok=True); raise
            progress(count+1,count+1,'Export complete')
        return out
