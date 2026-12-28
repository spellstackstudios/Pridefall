import threading, tkinter as tk
from tkinter import simpledialog, messagebox
import client as m
from plugins import wake, memory, providers, barge, workflows, screen_context
pm=m.plugin_manager

class Companion:
    def __init__(self,mic):
        self.mic=mic
        self.listener=barge.Listener()
        self.wake=wake.Wake()
        self.wake_error_seen=False
        self.single=False
        self.local="Ollama / "+providers.DEFAULT
        self.model=tk.StringVar(value=self.local)
        self.live=False
        self.history=[]
        self.session=0
        self.resume=False
        self.flags={}
        menu=mic.menu
        self.desk=None
        menu.add_command(label="Open conversation",command=lambda:self.desk.open())
        menu.add_command(label="Skydive",command=lambda:self.desk.fly())
        menu.add_command(label="Tasks",command=lambda:self.desk.open_tasks())
        menu.add_command(label="Desktop guide",command=lambda:self.desk.open_guide())
        menu.add_command(label="Memory and voice",command=lambda:self.desk.preferences())
        menu.add_command(label="Look",command=lambda:self.desk.preferences("Look"))
        menu.add_command(label="Preview voice",command=lambda:mic.reply("Hello, I am AI.Me. Your voice preview is working."))
        panel=m.ROOT.parent/"Maistro Control Panel.exe"
        if panel.is_file():
            import subprocess
            menu.add_command(label="Control panel",command=lambda:subprocess.Popen([str(panel),"--root",str(panel.parent)],cwd=str(panel.parent)))
        if m.DESKTOP_THREAD: menu.add_command(label="Read last Codex reply",command=self.read_last)
        from plugins.live_view import View
        self.view=View()
        self.watch=tk.BooleanVar(value=False)
        menu.add_checkbutton(label="Live View · local screen text",variable=self.watch,command=self.toggle_view)
        menu.add_separator()
        self.live_index=menu.index("end")+1
        menu.add_command(label="Start local conversation",command=self.toggle_live)
        for key,(name,_) in pm.COMPANION.items():
            flag=self.flags[key]=tk.BooleanVar(value=pm.enabled(key))
            menu.add_checkbutton(label=name,variable=flag,command=lambda k=key:self.changed(k))
        self.models=tk.Menu(menu,tearoff=False)
        menu.add_cascade(label="Model",menu=self.models)
        self.saved=tk.Menu(menu,tearoff=False,postcommand=self.list_saved)
        menu.add_cascade(label="Workflows",menu=self.saved)
        self.populate([])
        self.refresh()
        mic.root.after(100,self.monitor)

    def toggle_view(self):
        if self.watch.get() and pm.enabled("screen_vision"):
            self.view.start()
            self.mic.show("reply","Live View on. Reading primary screen text locally.")
        else:
            self.watch.set(False)
            self.view.stop()
            self.mic.show("reply","Live View off.")

    def visual(self,text,history,model):
        import io
        from plugins import screen_vision
        buf=io.BytesIO()
        with screen_vision.snapshot() as im:
            im.thumbnail((768,768))
            im.save(buf,"PNG")
        buf.seek(0)
        return providers.ask(model,text,buf,history)

    def read_last(self):
        if not m.DESKTOP_THREAD: return self.mic.reset("No local chat selected.")
        from face_overlay import last_reply
        if self.live: self.end_live()
        def work():
            try: m.events.put(("readback",last_reply(m.DESKTOP_THREAD)))
            except OSError: m.events.put(("readback","Cannot open the local conversation."))
        threading.Thread(target=work,daemon=True).start()

    def end_live(self):
        if not self.live: return
        self.live=False
        self.single=False
        self.session+=1
        self.resume=False
        self.mic.menu.entryconfigure(self.live_index,label="Start local conversation")
        self.mic.menu.entryconfigure("Model",state="normal")
        self.mic.audio.stop()
        if self.mic.mode=="listen": self.mic.abort()
        elif self.mic.mode!="preview": self.mic.reset("Local conversation ended.")

    def toggle_live(self,single=False):
        if self.desk and self.desk.flight:return self.desk.flight.listen()
        if self.live: return self.end_live()
        if self.mic.mode!="idle": return
        self.wake.pause()
        self.single=single
        self.mic.audio.warm()
        self.live=True
        self.session+=1
        self.mic.menu.entryconfigure(self.live_index,label="Stop local conversation")
        self.mic.menu.entryconfigure("Model",state="disabled")
        self.mic.pending=None
        self.mic.press()

    def again(self):
        self.resume=False
        self.mic.root.after(450,lambda:self.mic.press() if self.live and self.mic.mode=="idle" and not self.mic.audio.token else None)

    def on(self,key): return self.flags[key].get()
    def changed(self,key):
        pm.configure(key,self.on(key))
        if key=="providers" and not self.on(key): self.model.set(self.local)

        if key=="barge":
            self.mic.show("reply",f"Say {self.wake.phrase} during playback to interrupt. Speak after the chime." if self.on(key) else "Voice interruption off.")

    def monitor(self):
        mic=self.mic
        if not self.view.errors.empty():
            self.watch.set(False)
            mic.show("reply","Live View stopped. "+self.view.errors.get()[:100])
        if self.live and self.resume and mic.mode=="idle" and not mic.audio.token: self.again()
        tasks=self.desk.tasks if self.desk else None
        idle=bool(self.desk and not self.live and mic.mode=='idle' and not mic.audio.token
                  and not (tasks and tasks.job) and not self.desk.flight and not mic.editing)
        if self.wake.error and not self.wake_error_seen:
            mic.show("reply",self.wake.error)
        self.wake_error_seen=bool(self.wake.error)
        if self.wake.tick(idle):
            self.toggle_live(single=True)
        try:
            token=mic.audio.token if not (self.desk and self.desk.flight) and (self.live or self.on("barge")) and m.motion.track is not None and mic.mode=="idle" else None
            if self.listener.tick(token,self.wake.phrase):
                if self.wake.enabled and not self.live:self.toggle_live(single=True)
                else:mic.press()
        except Exception as exc:
            self.listener.stop()
            self.flags["barge"].set(False)
            mic.show("reply",str(exc))
        mic.root.after(90,self.monitor)

    def refresh(self):
        def worker():
            try: m.events.put(("models",providers.start()))
            except Exception as exc: m.events.put(("model_error",str(exc)))
        threading.Thread(target=worker,daemon=True).start()

    def commit(self,text,answer):
        self.history.extend([dict(role="user",content=text[:900]),dict(role="assistant",content=answer[:1200])])
        del self.history[:-8]
        if self.desk: self.desk.exchange(text,answer)

    def populate(self,names):
        if names:
            preferred = next((n for n in [providers.DEFAULT,providers.FAST] if n in names),names[0])
            self.local="Ollama / "+preferred
            if self.model.get()[9:] not in names:
                self.model.set(self.local)
        if self.desk: self.desk.models(names)
        self.models.delete(0,"end")
        for name in ["Ollama / "+n for n in names if "cloud" not in n.lower()]:
            self.models.add_radiobutton(label=name,value=name,variable=self.model,
                command=lambda:self.model.set(self.local) if not self.on("providers") else None)
        if not names: self.models.add_command(label="No Ollama models listed",state="disabled")
        self.models.add_command(label="Refresh local list",command=self.refresh)

    def list_saved(self):
        self.saved.delete(0,"end")
        if not self.on("workflows"):
            self.saved.add_command(label="Workflows disabled",state="disabled")
            return
        self.saved.add_command(label="Save new workflow…",command=self.create)
        for name,steps in workflows.load().items():
            self.saved.add_command(label=name,command=lambda t=steps:self.review(t))

    def create(self):
        mic=self.mic
        mic.editing=True
        try:
            name=simpledialog.askstring("AI.Me","Workflow name",parent=mic.pop)
            if not name: return
            steps=simpledialog.askstring("AI.Me","Instructions to review each time",parent=mic.pop,
                initialvalue=mic.draft if mic.mode=="review" else "")
            if not steps: return
            if name.strip() in workflows.load() and not messagebox.askyesno("AI.Me","Replace existing workflow?",parent=mic.pop): return
            workflows.save(name,steps)
        finally: mic.editing=False

    def review(self,text):
        mic=self.mic
        if mic.mode not in ("idle","listen"): return
        if screen_context.requested(text) and pm.enabled("screen_vision"):
            mic.reset("Opening screen preview…")
            mic.capture(text)
            return
        mic.audio.stop()
        mic.mode="review"
        mic.draft=text
        mic.screen.place_forget()
        mic.cancel.place(in_=mic.status,x=36,rely=.5,anchor="w")
        mic.btn.configure(text="Send",bg="#16775b")
        mic.show("mic","Review · "+self.model.get()+" · "+text)

    def route(self,target,text,path,session,history):
        if not target.startswith("Ollama / "): raise ValueError("Local models only")
        m.events.put(("answer",(session,text,providers.ask(target[9:],memory.with_notes(text) if not path else text,path,history))))




