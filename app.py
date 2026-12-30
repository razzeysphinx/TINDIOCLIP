"""TINDIOCLIP local desktop editing alpha. Python 3.10+ and FFmpeg tools."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import base64, subprocess, threading, queue, shutil
from pathlib import Path
from engine import Project, History, Renderer, probe
from scene_templates import TitleScene

BG='#10131b'; PANEL='#1b202c'; INK='#f1f5f9'; ACCENT='#69d5c5'
class Studio(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('TINDIOCLIP | Edit Studio • Alpha'); self.geometry('1240x790'); self.minsize(880,600); self.configure(bg=BG)
        self.p=Project(); self.history=History(); self.path=None; self.renderer=None; self.messages=queue.Queue(); self.player=None
        self.recovery=Path.home()/'.tindioclip'/'recovery.json'
        style=ttk.Style(self); style.theme_use('clam'); style.configure('.',background=PANEL,foreground=INK,fieldbackground=BG); style.configure('TButton',padding=7); style.configure('Treeview',background=BG,fieldbackground=BG,rowheight=30); style.map('Treeview',background=[('selected','#28585b')]); style.configure('TProgressbar',background=ACCENT,troughcolor=BG)
        top=tk.Frame(self,bg=BG); top.pack(fill='x',padx=16,pady=12)
        tk.Label(top,text='TINDIOCLIP',font=('Segoe UI',21,'bold'),fg=ACCENT,bg=BG).pack(side='left',padx=(0,22)); tk.Label(top,text='EDIT STUDIO  /  LOCAL ALPHA',fg='#a6b2c7',bg=BG).pack(side='left')
        for name,cmd in [('Export MP4',self.export),('Title HTML',self.title_scene),('Save',self.save),('Open',self.open),('New',self.new)]: ttk.Button(top,text=name,command=cmd).pack(side='right',padx=3)
        pane=ttk.Panedwindow(self,orient='horizontal'); pane.pack(fill='both',expand=True,padx=16)
        left=ttk.Frame(pane,padding=12); center=ttk.Frame(pane,padding=12); right=ttk.Frame(pane,padding=12); pane.add(left,weight=1); pane.add(center,weight=4); pane.add(right,weight=1)
        ttk.Label(left,text='PROJECT MEDIA',font=('Segoe UI',11,'bold')).pack(anchor='w'); ttk.Button(left,text='+ Import videos',command=self.import_media).pack(fill='x',pady=8)
        self.media=tk.Listbox(left,bg=BG,fg=INK,selectbackground='#28585b',highlightthickness=0,width=24); self.media.pack(fill='both',expand=True)
        ttk.Label(center,text='SOURCE PREVIEW (before effects)',font=('Segoe UI',11,'bold')).pack(anchor='w'); self.preview=tk.Label(center,text='Select a timeline clip',bg='#07090e',fg='#a6b2c7'); self.preview.pack(fill='both',expand=True,pady=8)
        ttk.Button(center,text='▶ Play selected trim (external player)',command=self.play).pack()
        ttk.Label(right,text='CLIP INSPECTOR',font=('Segoe UI',11,'bold')).pack(anchor='w'); self.entries={}
        for key,label in [('start','In point (sec)'),('end','Out point (sec)'),('volume','Volume (0–2)'),('brightness','Brightness (-1–1)'),('saturation','Saturation (0–3)'),('fade_in','Fade in (sec)'),('fade_out','Fade out (sec)')]:
            ttk.Label(right,text=label).pack(anchor='w',pady=(4,2)); e=ttk.Entry(right,width=16); e.pack(fill='x'); self.entries[key]=e
        ttk.Button(right,text='Apply clip settings',command=self.apply).pack(fill='x',pady=12)
        ttk.Label(right,text='EXPORT SIZE').pack(anchor='w',pady=(4,2)); self.size=tk.StringVar(value='1920x1080'); ttk.Combobox(right,textvariable=self.size,values=['1920x1080','1280x720','1080x1920','640x360'],state='readonly',width=14).pack(fill='x')
        bar=ttk.Frame(self,padding=8); bar.pack(fill='x',padx=16,pady=(8,0)); ttk.Label(bar,text='SEQUENCE',font=('Segoe UI',11,'bold')).pack(side='left',padx=5)
        for name,cmd in [('↑',lambda:self.move(-1)),('↓',lambda:self.move(1)),('Split',self.split),('Remove',self.remove),('Relink',self.relink),('Undo',self.undo),('Redo',self.redo)]: ttk.Button(bar,text=name,command=cmd).pack(side='left',padx=2)
        self.total=ttk.Label(bar,text='0.00 sec'); self.total.pack(side='right')
        self.tree=ttk.Treeview(self,columns=('file','start','end','length','volume'),show='headings',height=6,selectmode='browse'); self.tree.pack(fill='x',padx=16)
        for key,label,w in [('file','Clip',380),('start','In (s)',90),('end','Out (s)',90),('length','Duration (s)',110),('volume','Volume',90)]: self.tree.heading(key,text=label); self.tree.column(key,width=w,stretch=key=='file')
        self.tree.bind('<<TreeviewSelect>>',self.select)
        bottom=ttk.Frame(self,padding=8); bottom.pack(fill='x',padx=16,pady=8); self.status=tk.StringVar(value='Ready • original files are preserved'); ttk.Label(bottom,textvariable=self.status).pack(side='left'); self.progress=ttk.Progressbar(bottom,length=160,maximum=100); self.progress.pack(side='right'); ttk.Button(bottom,text='Cancel export',command=self.cancel).pack(side='right',padx=5)
        self.bind('<Control-z>',lambda e:self.undo()); self.bind('<Control-y>',lambda e:self.redo()); self.bind('<Control-s>',lambda e:self.save()); self.after(100,self.poll); self.protocol('WM_DELETE_WINDOW',self.close)
        if not all(shutil.which(x) for x in ('ffmpeg','ffprobe')): self.status.set('Install FFmpeg and ffprobe on PATH before importing')
        if self.recovery.exists() and messagebox.askyesno('Recovery','Restore the last autosaved timeline?'):
            try: self.p=Project.loads(self.recovery.read_text(encoding='utf-8'))
            except Exception as e: messagebox.showerror('Recovery',str(e))
        self.refresh()
    def refresh(self,idx=None):
        self.tree.delete(*self.tree.get_children()); self.media.delete(0,'end'); seen=set()
        for i,c in enumerate(self.p.clips):
            self.tree.insert('', 'end',iid=str(i),values=(Path(c.path).name,f'{c.start:.3f}',f'{c.end:.3f}',f'{c.end-c.start:.3f}',f'{c.volume:.2f}'))
            if c.path not in seen: self.media.insert('end',Path(c.path).name); seen.add(c.path)
        self.total.configure(text=f'{self.p.duration:.2f} sec')
        if idx is not None and 0<=idx<len(self.p.clips): self.tree.selection_set(str(idx))
        else: self.preview.configure(image='',text='Select a timeline clip')
    def changed(self,old,idx=None):
        self.history.record(old); self.refresh(idx); self.autosave()
    def autosave(self):
        try: self.p.save(self.recovery)
        except Exception as e: self.status.set('Autosave failed: '+str(e))
    def index(self):
        s=self.tree.selection(); return int(s[0]) if s else None
    def error(self,e): messagebox.showerror('TINDIOCLIP',str(e))
    def import_media(self):
        paths=filedialog.askopenfilenames(filetypes=[('Videos','*.mp4 *.mov *.mkv *.webm *.avi'),('All files','*')]); old=Project.loads(self.p.dumps())
        for f in paths:
            try: self.p.add(f)
            except Exception as e: self.error(e)
        if len(self.p.clips)!=len(old.clips): self.changed(old,len(self.p.clips)-1)
    def select(self,event=None):
        i=self.index();
        if i is None: return
        c=self.p.clips[i]
        for key,e in self.entries.items(): e.delete(0,'end'); e.insert(0,str(getattr(c,key)))
        try:
            data=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-ss',str(c.start),'-i',c.path,'-frames:v','1','-vf','scale=640:360:force_original_aspect_ratio=decrease','-threads','1','-f','image2pipe','-vcodec','png','-'],timeout=15)
            self.image=tk.PhotoImage(data=base64.b64encode(data)); self.preview.configure(image=self.image,text='')
        except Exception: self.preview.configure(image='',text='Preview unavailable • check source file')
    def apply(self):
        i=self.index();
        if i is None: return
        old=Project.loads(self.p.dumps()); c=self.p.clips[i]
        try:
            for key,e in self.entries.items(): setattr(c,key,float(e.get()))
            c.validate()
            if c.end>probe(c.path)['duration']+0.03: raise ValueError('Out point exceeds source duration')
        except Exception as e: self.p=old; self.error(e); return
        self.changed(old,i)
    def split(self):
        i=self.index();
        if i is None:return
        c=self.p.clips[i]; at=simpledialog.askfloat('Split','Source time (seconds)',initialvalue=(c.start+c.end)/2)
        if at is None:return
        old=Project.loads(self.p.dumps())
        try:self.p.split(i,at); self.changed(old,i)
        except Exception as e:self.error(e)
    def move(self,d):
        i=self.index();
        if i is None or not 0<=i+d<len(self.p.clips):return
        old=Project.loads(self.p.dumps()); self.p.clips[i],self.p.clips[i+d]=self.p.clips[i+d],self.p.clips[i]; self.changed(old,i+d)
    def remove(self):
        i=self.index();
        if i is None:return
        old=Project.loads(self.p.dumps()); self.p.clips.pop(i); self.changed(old,min(i,len(self.p.clips)-1))
    def relink(self):
        i=self.index()
        if i is None:return
        f=filedialog.askopenfilename(title='Select replacement media')
        if not f:return
        old=Project.loads(self.p.dumps())
        try:self.p.relink(self.p.clips[i].path,f); self.changed(old,i)
        except Exception as e:self.error(e)
    def undo(self): self.p=self.history.undo(self.p); self.refresh(); self.autosave()
    def redo(self): self.p=self.history.redo(self.p); self.refresh(); self.autosave()
    def new(self):
        if self.p.clips and not messagebox.askyesno('New project','Discard current unsaved changes?'):return
        self.p=Project(); self.path=None; self.history=History(); self.refresh(); self.autosave()
    def open(self):
        f=filedialog.askopenfilename(filetypes=[('TINDIOCLIP project','*.tclip.json'),('JSON','*.json')]);
        if not f:return
        try:
            p=Project.loads(Path(f).read_text(encoding='utf-8'))
            if self.p.clips and not messagebox.askyesno('Open project','Replace the current timeline? Save first if needed.'):return
            self.p=p; self.path=f; self.history=History(); self.refresh(); self.autosave(); self.status.set('Project opened')
        except Exception as e:self.error(e)
    def save(self):
        f=self.path or filedialog.asksaveasfilename(defaultextension='.tclip.json',filetypes=[('TINDIOCLIP project','*.tclip.json')]);
        if not f:return
        try:self.p.save(f); self.path=f; self.status.set('Project saved')
        except Exception as e:self.error(e)
    def play(self):
        i=self.index();
        if i is None:return
        c=self.p.clips[i]
        try:
            if self.player and self.player.poll() is None:self.player.terminate()
            self.player=subprocess.Popen(['ffplay','-autoexit','-ss',str(c.start),'-t',str(c.end-c.start),'-volume',str(min(100,int(c.volume*100))),c.path],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        except Exception as e:self.error(e)
    def title_scene(self):
        title=simpledialog.askstring('Title scene','Title (max 80 characters)')
        if title is None:return
        subtitle=simpledialog.askstring('Title scene','Subtitle (optional, max 160 characters)')
        if subtitle is None:return
        duration=simpledialog.askfloat('Title scene','Duration (seconds)',initialvalue=4,minvalue=.5,maxvalue=60)
        if duration is None:return
        target=filedialog.asksaveasfilename(title='Name a new scene directory')
        if not target:return
        try:
            w,h=map(int,self.size.get().split('x'))
            TitleScene(title,subtitle,duration=duration,width=w,height=h).export(target)
            self.status.set('Editable HTML scene exported (not rendered)')
        except Exception as e:self.error(e)
    def export(self):
        if self.renderer:return
        if not self.p.clips:self.error('Import a video first');return
        f=filedialog.asksaveasfilename(defaultextension='.mp4',filetypes=[('MP4 video','*.mp4')]);
        if not f:return
        p=Project.loads(self.p.dumps()); w,h=map(int,self.size.get().split('x')); self.renderer=Renderer(); self.progress['value']=0
        def task():
            try:self.renderer.export(p,f,w,h,progress=lambda n,t,s:self.messages.put(('progress',n/t*100,s))); self.messages.put(('done',f))
            except Exception as e:self.messages.put(('error',str(e)))
        threading.Thread(target=task,daemon=True).start()
    def cancel(self):
        if self.renderer:self.renderer.cancel(); self.status.set('Cancelling…')
    def poll(self):
        try:
            while True:
                msg=self.messages.get_nowait()
                if msg[0]=='progress': self.progress['value']=msg[1]; self.status.set(msg[2])
                else:
                    self.renderer=None; self.status.set('Export complete' if msg[0]=='done' else msg[1]);
                    if msg[0]=='error':self.error(msg[1])
                    else:messagebox.showinfo('Export complete',msg[1])
        except queue.Empty: pass
        self.after(100,self.poll)
    def close(self):
        if self.renderer: self.cancel(); messagebox.showinfo('Export','Export cancellation requested. Close after the job finishes.'); return
        if self.player and self.player.poll() is None:self.player.terminate()
        self.autosave(); self.destroy()

if __name__=='__main__': Studio().mainloop()
