import tkinter as tk
import conversation,neural_mic,look
from look import BG,CARD,MINT,FG,font
from tkinter import ttk,messagebox
import json,subprocess as sp,threading,queue
from pathlib import Path
HERE=Path(__file__).parent
CONFIG=HERE/"microphone.json"
CMD=["powershell.exe","-NoProfile","-NonInteractive","-File",str(HERE/"meter.ps1")]

def choose(mic):
    if mic.mode!="idle" or mic.features.live:
        mic.show("reply","Stop the conversation or finish dictation before changing microphones.")
        return
    if mic.editing:return
    flight=mic.features.desk.flight if mic.features.desk else None
    if flight:flight.stop()
    mic.editing=True
    mic.features.wake.pause()
    mic.audio.stop()
    panel=tk.Toplevel(mic.root,bg=BG,padx=18,pady=16)
    panel.withdraw()
    panel.title("AI.Me  /  Test dictation")
    panel.attributes("-topmost",True)
    panel.resizable(False,False)
    tk.Label(panel,text="Microphone",font=font(15,1),bg=BG,fg=MINT).pack(anchor="w")
    picker=ttk.Combobox(panel,width=58,state="disabled",font=font(10))
    picker.pack(fill="x",pady=10)
    tk.Label(panel,text="Offline speech model",bg=BG,fg=MINT,font=font(11,1)).pack(anchor="w")
    models=list(neural_mic.MODELS)
    model=ttk.Combobox(panel,values=list(neural_mic.MODELS.values()),state="readonly",width=58,font=font(10))
    model.current(models.index(neural_mic.selected()))
    model.pack(fill="x",pady=8)
    tk.Label(panel,text="Test transcript   ·   Local only, never sent to Maistro",bg=BG,fg=FG,font=font(10)).pack(anchor="w")
    transcript=look.Text(panel,width=52,height=7,bg=CARD,fg=FG,font=font(11),
                       wrap="word",padx=9,pady=7,state="disabled")
    transcript.pack(fill="both",pady=8)
    def display(line=None):
        transcript.configure(state="normal")
        if line is None:transcript.delete("1.0","end")
        else:transcript.insert("end",line+"\n");transcript.see("end")
        transcript.configure(state="disabled")
    meter=ttk.Progressbar(panel,maximum=100)
    meter.pack(fill="x")
    info=tk.StringVar(value="Finding recording devices…")
    tk.Label(panel,textvariable=info,bg=BG,fg=FG,font=font(10),wraplength=look.scaled(470)).pack(anchor="w",pady=10)
    events=queue.Queue()
    items=[]
    proc=voice=None
    generation=0
    def stop(*args):
        nonlocal proc,generation,voice
        if voice:
            voice.close()
            voice=None
        dictate.configure(text="Test dictation")
        generation+=1
        if proc and proc.poll() is None: proc.terminate()
        proc=None
        meter["value"]=0
        test.configure(text="Test mic")
        info.set("Choose Test dictation to compare models or Save to apply.")
    def close():
        stop()
        mic.editing=False
        if flight and flight.active:flight.caption.set("Microphone paused. Choose Resume to continue with the saved speech model.")
        panel.destroy()
    def save():
        if picker.current()<0:return
        data=dict(items[picker.current()],model=models[model.current()])
        try:
            tmp=CONFIG.with_suffix(".tmp")
            tmp.write_text(json.dumps(data),encoding="utf8")
            tmp.replace(CONFIG)
        except OSError as e:
            messagebox.showerror("Microphone",str(e),parent=panel)
            return
        neural_mic.preload()
        close()
        mic.show("reply","Saved · "+data["name"]+" · "+neural_mic.MODELS[data["model"]])
    def load():
        try:
            devices=json.loads(sp.check_output(CMD,creationflags=sp.CREATE_NO_WINDOW,timeout=10))
            events.put(("list",devices))
        except Exception as e:events.put(("error",str(e)))
    def start():
        nonlocal proc
        if proc:return stop()
        if picker.current()<0:return
        stop()
        device=items[picker.current()]
        info.set("Opening microphone…")
        test.configure(text="Stop test")
        proc=sp.Popen(CMD+[device["id"] or "default"],stdout=sp.PIPE,stderr=sp.PIPE,creationflags=sp.CREATE_NO_WINDOW)
        def read(p,tag):
            for line in p.stdout:
                if line.strip().isdigit():events.put((tag,int(line)))
            events.put((tag,None if not p.wait() else "error"))
        threading.Thread(target=read,args=(proc,generation),daemon=True).start()
    def begin():
        nonlocal voice
        if voice:return stop()
        if picker.current()<0:
            info.set("Select your microphone first.")
            return
        stop()
        try:
            voice=conversation.Conversation(models[model.current()],items[picker.current()])
            dictate.configure(text="Stop dictation")
            display("— "+model.get()+" —")
            info.set("Loading offline model…")
        except Exception as exc:info.set(str(exc)[:160])
    def poll():
        while voice and not voice.events.empty():
            msg=voice.events.get_nowait()
            if msg=="~ready":info.set("Listening · Speak naturally, then pause to see the text.")
            elif msg=="~speech":info.set("Hearing speech…")
            elif msg=="~decoding":info.set("Transcribing locally…")
            elif msg.startswith("="):display(msg[1:].strip() or "(No words recognized)")
            elif msg.startswith("!"):
                stop()
                info.set(msg[1:180])
        while not events.empty():
            tag,val=events.get()
            if tag=="list":
                items.extend([dict(name="Windows default",id="")]+val)
                picker.configure(values=[d["name"] for d in items],state="readonly")
                try: saved=json.loads(CONFIG.read_text()).get("id","")
                except (OSError,ValueError):saved=""
                index=next((i for i,d in enumerate(items) if d["id"]==saved),-1)
                if index>=0: picker.current(index)
                info.set("Choose Test dictation to see the words you speak." if index>=0 else "Saved device disconnected. Choose another microphone.")
            elif tag=="error":info.set("Cannot list microphones. "+val[:90])
            elif tag==generation:
                if isinstance(val,int):
                    meter["value"]=min(100,val*3)
                    info.set(f"Listening · level {val}/100   |   Speak now. No audio is saved.")
                else:
                    stop()
                    info.set("Could not open device. Check mute and microphone access." if val else "Test ended. Choose Save to use this input.")
        panel.after(60,poll)
    dictate=ttk.Button(panel,text="Test dictation",command=begin)
    dictate.pack(side="left",padx=(0,5))
    ttk.Button(panel,text="Clear",command=display).pack(side="left",padx=(0,5))
    model.bind("<<ComboboxSelected>>",stop)
    test=ttk.Button(panel,text="Test mic",command=start)
    test.pack(side="left")
    ttk.Button(panel,text="Save",command=save).pack(side="right")
    ttk.Button(panel,text="Cancel",command=close).pack(side="right",padx=8)
    picker.bind("<<ComboboxSelected>>",stop)
    panel.protocol("WM_DELETE_WINDOW",close)
    panel.bind("<Escape>",lambda e:close())
    look.dress(panel)
    look.reveal(panel)
    panel.update_idletasks()
    panel.grab_set()
    threading.Thread(target=load,daemon=True).start()
    poll()
    mic.root.wait_window(panel)
