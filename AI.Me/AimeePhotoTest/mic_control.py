import ctypes as c
from ctypes import wintypes as w
import threading, queue, time, winsound
from pathlib import Path
import tkinter as tk
from tkinter import simpledialog, messagebox
import client as m
import neural_mic
import look
from look import BG,CARD,EDGE,MINT,FG,SUB,SEL,ON,DANGER,ONDANGER,font

CONFIG=Path(__file__).with_name("mic-shortcut.txt")
api=c.WinDLL("user32",use_last_error=True)

def parse(value):
    parts=value.upper().replace(" ","").split("+")
    key=parts.pop()
    mods={"CTRL":2,"ALT":1,"SHIFT":4}
    if key in ("HOME","*","NUMPAD*","MULTIPLY") and not parts:
        return 0x4000, 0x24 if key=="HOME" else 0x6A
    if not parts or any(x not in mods for x in parts) or len(set(parts))!=len(parts):
        raise ValueError("Use Home, * (numpad), or a modified key such as Ctrl+Alt+M.")
    if key in [f"F{i}" for i in range(1,12)]: vk=111+int(key[1:])
    elif len(key)==1 and key.isascii() and key.isalnum(): vk=ord(key)
    else: raise ValueError("Choose a letter, digit or F1–F11.")
    return 0x4000+sum(mods[x] for x in parts),vk

class Mic:
    def __init__(self,root,audio):
        self.root,self.audio=root,audio
        self.mode="idle"
        self.jobs=queue.Queue()
        self.key=""
        self.sky_key=""
        self.pending=None
        self.editing=False

    def attach(self,pop,status,caption,menu):
        self.pop=pop
        self.status=status
        small=dict(font=font(9,1,fixed=1),padx=7,pady=3)
        self.btn=look.Button(pop,text="Mic",command=self.press,bg=SEL,fg=FG,**small)
        self.btn.place(in_=status,relx=1,x=-88,rely=.5,anchor="e")
        self.screen=look.Button(pop,text="Screen",command=self.capture,bg=CARD,fg=FG,**small)
        self.screen.place(in_=status,relx=1,x=-132,rely=.5,anchor="e")
        self.cancel=look.Button(pop,text="Cancel",command=self.abort,bg=DANGER,fg=ONDANGER,**small)
        menu.add_command(label="Set mic shortcut…",command=self.settings)
        from mic_picker import choose
        menu.add_command(label="Microphone…",command=lambda:choose(self))
        self.menu=menu
        self.picture=None
        from companion import Companion
        self.features=Companion(self)

    def start(self,show,reply):
        self.show,self.reply=show,reply
        self.key_thread=threading.Thread(target=self.keys,daemon=True)
        self.key_thread.start()
        try:key=CONFIG.read_text(encoding='utf-8-sig').strip()
        except (OSError,UnicodeError):key=''
        self.jobs.put((key or 'Ctrl+Alt+M',True))
        self.root.after(40,self.poll)

    def shutdown_keys(self):
        self.jobs.put(None)
        if getattr(self,'key_thread',None):
            self.key_thread.join(timeout=1)

    def keys(self):
        msg=w.MSG()
        active=0
        combo=None
        # The same shortcut starts Skydive and stops it.
        for value in ('Ctrl+Alt+S','Ctrl+Alt+Shift+S','Ctrl+Shift+F10'):
            if api.RegisterHotKey(None,9,*parse(value)):
                self.sky_key=value
                break
        try:
            while True:
                try:
                    job=self.jobs.get(timeout=.03)
                except queue.Empty:
                    job=False
                if job is None:return
                if job:
                    preferred,startup=job
                    choices=[preferred]
                    if startup:
                        choices+=['Ctrl+Alt+Shift+M','Ctrl+Alt+F10','Ctrl+Shift+F9']
                    for value in choices:
                        try:
                            flags,vk=parse(value)
                        except ValueError as exc:
                            reason=str(exc)
                            continue
                        slot=3-active if active else 1
                        if (flags,vk)!=combo:
                            if not api.RegisterHotKey(None,slot,flags,vk):
                                reason=f'{value} is in use or reserved. Try a different shortcut.'
                                continue
                            if active:api.UnregisterHotKey(None,active)
                            active,combo=slot,(flags,vk)
                        m.events.put(('bound',(value,preferred,startup)))
                        break
                    else:
                        if startup:
                            m.events.put(('shortcut_notice','Mic shortcut unavailable. Use Mic or right-click the companion to choose a shortcut.'))
                        else:m.events.put(('keyerror',reason))
                while api.PeekMessageW(c.byref(msg),None,786,786,1):
                    if active and msg.wParam==active:m.events.put(('hotkey',''))
                    elif msg.wParam==9:m.events.put(('skydive',''))
        finally:
            if active:api.UnregisterHotKey(None,active)
            if self.sky_key:api.UnregisterHotKey(None,9)

    def settings(self):
        self.editing=True
        try:
            value=simpledialog.askstring('Mic shortcut','Enter Home, * (numpad), Shift+8 or Ctrl+Alt+M',
                                         initialvalue=self.key or 'Ctrl+Alt+M',parent=self.pop)
            if value and value.strip():self.jobs.put((value.strip(),False))
        finally:self.editing=False

    def shortcut_notice(self,text):
        if self.features.desk:self.features.desk.note(text)
        self.show('reply',text)

    def bound(self,value,preferred,startup):
        self.key=value
        self.menu.entryconfigure(0,label='Mic shortcut · '+value+'…')
        if startup:
            if value!=preferred:
                self.shortcut_notice(f'{preferred} unavailable. Using {value} for this session.')
            return
        try:
            tmp=CONFIG.with_suffix('.tmp')
            tmp.write_text(value,encoding='utf8')
            tmp.replace(CONFIG)
        except OSError:self.shortcut_notice('Shortcut active for this session only.')

    def poll(self):
        while not m.events.empty():
            kind,value=m.events.get_nowait()
            if kind=="bound": self.bound(*value)
            elif kind=="shortcut_notice": self.shortcut_notice(value)
            elif kind=="keyerror": messagebox.showwarning("Mic shortcut",value,parent=self.pop)
            elif kind=="skydive" and self.features.desk:self.features.desk.toggle_fly()
            elif kind=="hotkey" and not self.editing:
                if self.mode=="preview" and getattr(self,"preview_mic",None):
                    self.preview_mic()
                else: self.press()
            elif kind=="partial" and self.mode=="preview" and getattr(self,"preview_status",None):
                self.preview_status.set("Listening… Pause to finish." if value=="Listening now" else value[-80:])
            elif kind=="partial" and self.mode=="listen": self.show("mic","Listening… Pause to finish." if value=="Listening now" else "Listening… "+value[-180:])
            elif kind=="heard":
                if self.mode=="cancel": self.reset("Cancelled.")
                elif not value:
                    if self.features.live: self.features.end_live()
                    self.reset("No speech detected. Mic off.")
                elif value.lower().strip(" .!?") in ("read last reply","read codex","read the last reply"):
                    if self.features.single:self.features.end_live()
                    self.reset("Reading locally")
                    self.features.read_last()
                elif self.features.desk and self.guide_phrase(value):
                    continue
                elif self.features.live:
                    self.live_question(value)
                else:
                    self.features.review(value)
            elif kind=="local_turn":
                session,answer,error=value
                if self.features.live and session==self.features.session:
                    if error:
                        self.features.end_live()
                        self.reset(error)
                    else:
                        self.reset("Local reply")
                        self.features.commit(self.live_text,answer)
                        if self.features.single:
                            self.features.end_live()
                        else:
                            self.features.resume=True
                        self.reply(answer)
            elif kind=="readback": self.reply(value)
            elif kind=="models": self.features.populate(value)
            elif kind=="model_error":
                self.show("reply","Ollama: "+value[:125])
                if self.features.desk: self.features.desk.note(value[:180])
            elif kind=="answer":
                token,question,answer=value
                if token!=self.features.session: continue
                self.features.commit(question,answer)
                self.reset("Reply received.")
                self.reply(answer)
            elif kind=="send_error":
                token,error=value
                if token==self.features.session:
                    failed=self.draft
                    self.reset(error)
                    if self.features.desk:
                        self.features.desk.retry(failed)
                        self.features.desk.note(error)
            elif kind=="end":
                if self.features.live: self.features.end_live()
                self.reset(value)
            elif kind=="audio_error" and self.mode=="idle": self.show("reply","Speech unavailable. "+value)
        self.root.after(45,self.poll)

    def guide_phrase(self,value):
        from plugins import task_plan
        desk=self.features.desk
        if desk.tasks and desk.tasks.job and value.lower().strip(" .!?") in ("stop task","cancel task"):
            desk.tasks.stop()
            self.reset("Stopping task.")
            return True
        if desk.flight or value.casefold().strip(' .!?') in ('start skydive','open skydive'):
            if self.features.live:self.features.end_live()
            self.reset('Skydive')
            if desk.flight:
                if value.casefold().strip(' .!?') in ('exit skydive','close skydive'):desk.flight.close()
                else:desk.flight.ask(value)
            else:desk.fly()
            return True
        if desk.website(value):return True
        goal=task_plan.app_goal(value)
        from plugins import pilot
        if goal and pilot.wants(value):
            if self.features.live:self.features.end_live()
            self.reset('Working on it.')
            desk.fly(goal)
            return True
        if goal:
            if self.features.live:self.features.end_live()
            self.reset('Review desktop task.')
            desk.open_tasks(goal,desktop=True)
            return True
        from plugins import screen_context
        if self.features.live and not self.features.on('screen_context') and screen_context.requested(value):
            self.features.end_live()
            self.capture(value)
            return True
        task=task_plan.request(value)
        if task is not None:
            if self.features.live:self.features.end_live()
            self.reset("Review the task before running.")
            desk.open_tasks(task,desktop=task_plan.desktop_request(value))
            return True
        from plugins.guide import guide_request
        goal=guide_request(value)
        if goal is None:return False
        if self.features.live:self.features.end_live()
        self.reset("Choose the window to inspect.")
        self.features.desk.open_guide(goal)
        return True

    def capture(self,question_text="What do you see on my screen?"):
        self.question_text=question_text
        if self.mode!="idle" or self.features.live: return
        if not m.plugin_manager.enabled("screen_vision"):
            self.show("reply","Screen Vision is disabled in Plugin Center.")
            return
        self.mode="preview"
        self.audio.stop()
        self.pop.withdraw()
        desk=self.features.desk
        self.restore_chat=bool(desk and desk.w.winfo_viewable())
        if self.restore_chat:desk.w.withdraw()
        self.root.after(280,self.preview_screen)

    def preview_screen(self):
        from plugins import screen_vision as vision
        from PIL import ImageTk
        try:
            try:image=vision.snapshot()
            finally:
                if getattr(self,'restore_chat',False):self.features.desk.w.deiconify()
            with image:
                thumb=image.copy()
                thumb.thumbnail((min(820,self.root.winfo_screenwidth()-80),
                                 min(460,self.root.winfo_screenheight()-240)))
                panel=tk.Toplevel(self.root,bg=BG)
                panel.withdraw()
                panel.title("AI.Me  /  Share primary screen")
                panel.attributes("-topmost",True)
                panel.photo=ImageTk.PhotoImage(thumb)
                tk.Label(panel,image=panel.photo,bd=0,bg=BG).pack(padx=12,pady=12)
                question=look.Entry(panel,font=font(11),bg=CARD,fg=FG,insertbackground=MINT,disabledbackground=CARD)
                question.insert(0,self.question_text)
                question.pack(fill="x",padx=12)
                question.select_range(0,"end")
                tk.Label(panel,text="Send shares this image with the local model. No screenshot is saved.",
                         wraplength=540,bg=BG,fg=SUB,font=font(10)).pack(padx=12,pady=8)
                state=tk.StringVar(value="Click Mic or press "+self.key+" to dictate your question.")
                self.preview_status=state
                tk.Label(panel,textvariable=state,bg=BG,fg=FG,font=font(10),wraplength=540).pack()
                busy=False
                closing=False
                result=queue.Queue()
                def listen():
                    try:
                        raw=neural_mic.dictate()
                        result.put((raw[1:].strip() if raw.startswith("=") else "",""))
                    except InterruptedError: result.put(("","Cancelled."))
                    except Exception as exc: result.put(("",str(exc)[:150]))
                def ready():
                    nonlocal busy
                    try: text,error=result.get_nowait()
                    except queue.Empty:
                        panel.after(60,ready)
                        return
                    busy=False
                    if closing:
                        panel.destroy()
                        return
                    question.configure(state="normal")
                    submit.configure(state="normal")
                    record.configure(text="Mic",bg=CARD,fg=FG)
                    if text:
                        question.delete(0,"end")
                        question.insert(0,text)
                    state.set(error or ("Review your question, then Send to the local model." if text else "No speech detected. Try Mic again."))
                    winsound.MessageBeep(winsound.MB_OK)
                def dictate():
                    nonlocal busy
                    if busy:
                        m.stop()
                        return
                    busy=True
                    m.interrupt.clear()
                    state.set("Starting mic… Speak after the chime.")
                    record.configure(text="Cancel mic",bg=DANGER,fg=ONDANGER)
                    question.configure(state="disabled")
                    submit.configure(state="disabled")
                    threading.Thread(target=listen,daemon=True).start()
                    panel.after(60,ready)
                def discard(*_):
                    nonlocal closing
                    if busy:
                        closing=True
                        m.stop()
                    else: panel.destroy()
                self.preview_mic=dictate
                record=look.Button(panel,text="Mic",command=dictate,bg=CARD,fg=FG)
                record.pack(side="left",padx=12)
                def send():
                    if busy: return
                    if not m.plugin_manager.enabled("screen_vision"):
                        panel.destroy()
                        return
                    try:
                        import io
                        path=io.BytesIO()
                        image.save(path,"PNG")
                        path.seek(0)
                    except OSError as exc:
                        messagebox.showerror("Screen Vision",str(exc),parent=panel)
                        return
                    prompt=question.get().strip() or "What do you see on my screen?"
                    self.draft=prompt
                    self.picture=path
                    self.mode="review"
                    panel.destroy()
                submit=look.Button(panel,text="Send to local vision",command=send,bg=MINT,fg=ON)
                submit.pack(side="right",padx=12,pady=12)
                look.Button(panel,text="Discard",command=discard).pack(side="right")
                panel.bind("<Escape>",discard)
                panel.protocol("WM_DELETE_WINDOW",discard)
                look.dress(panel)
                look.reveal(panel)
                panel.update_idletasks()
                panel.grab_set()
                question.focus_set()
                self.root.wait_window(panel)
                self.preview_mic=None
                self.preview_status=None
            self.pop.deiconify()
            if self.mode=="review": self.press()
            else: self.reset("Screenshot discarded.")
        except Exception as exc:
            self.pop.deiconify()
            self.reset("Screen Vision: "+str(exc)[:170])

    def live_question(self,text):
        from plugins import providers,screen_context,screen_vision
        if text.strip().lower().rstrip(".!?") in ("stop listening","end conversation","goodbye","stop talking"):
            self.mode="idle"
            self.features.end_live()
            return
        if text.lower().strip(" .!?")=="stop live view":
            self.features.watch.set(False)
            self.features.toggle_view()
            self.reset("Live View off.")
            if self.features.single:self.features.end_live()
            else:self.features.resume=True
            return
        self.mode="thinking"
        self.btn.configure(text="End",bg=DANGER,fg=ONDANGER)
        self.cancel.place_forget()
        session=self.features.session
        self.live_text=text
        model=self.features.model.get()[9:]
        history=list(self.features.history)
        see=self.features.on("screen_context") and screen_context.requested(text)
        if see and not m.plugin_manager.enabled("screen_vision"):
            self.features.end_live()
            self.reset("Screen Vision disabled.")
            return
        self.show("mic",("Reading primary screen locally… " if see else "Local · ")+text[:140])
        def work():
            try:
                import re
                context=self.features.view.context()
                visual=bool(re.search(r"\b(colou?r|image|photo|picture|icon|graph|video|layout|look like|visually)\b",text,re.I))
                if see:
                    answer=self.features.visual(text,history,model)
                elif context and not visual and (re.search(r"\b(this|here|doing|reading|visible|window|app|screen|page|error|button|working on)\b",text,re.I)):
                    answer=providers.ask(model,context+"\nEnd screen. My question: "+text,None,list(history))

                elif (visual and self.features.view.active and m.plugin_manager.enabled("screen_vision")):
                    answer=self.features.visual(text,history,model)
                else:
                    from plugins import memory
                    answer=providers.ask(model,memory.with_notes(text),None,history)
                result=(session,answer,None)
            except Exception as exc: result=(session,None,str(exc)[:180])
            m.events.put(("local_turn",result))
        threading.Thread(target=work,daemon=True).start()

    def abort(self):
        if self.mode=="send":
            self.features.session+=1
            self.reset("Reply discarded.")
            return
        if self.features.live:
            self.audio.stop()
            self.features.live=False
            self.features.single=False
            self.features.resume=False
            self.features.session+=1
            self.menu.entryconfigure(self.features.live_index,label="Start local conversation")
            self.menu.entryconfigure("Model",state="normal")
        if self.mode=="listen":
            self.mode="cancel"
            m.stop()
        elif self.mode=="review": self.reset("Draft discarded.")

    def press(self):
        if self.features.desk and self.features.desk.flight:return self.features.desk.flight.listen()
        if self.mode=="thinking": return self.features.end_live()
        if self.features.live and self.mode=="listen": return self.features.end_live()
        if self.features.live: self.features.resume=False
        if self.mode=="listen": return self.abort()
        if self.mode not in ("idle","review"): return
        self.features.wake.pause()
        sending=self.mode=="review"
        target=self.features.model.get()
        self.screen.place_forget()
        self.mode="send" if sending else "listen"
        self.audio.stop()
        m.interrupt.clear()
        if sending:
            self.features.session+=1
            token=self.features.session
            draft,picture=self.draft,self.picture
            history=list(self.features.history)
            self.cancel.place(in_=self.status,x=36,rely=.5,anchor="w")
            self.btn.configure(text="…")
            self.show("mic","Sending to "+target+"…")
        else:
            self.cancel.place(in_=self.status,x=36,rely=.5,anchor="w")
            self.btn.configure(text="● Stop",bg=DANGER,fg=ONDANGER)
            self.show("mic","Local conversation · Speak after the chime." if self.features.live else "Starting mic… Speak after the chime.")
        def work():
            try:
                if sending:
                    self.features.route(target,draft,picture,token,history)
                else:
                    raw=neural_mic.dictate()
                    text=raw[1:].strip() if raw.startswith("=") else ""
                    winsound.MessageBeep(winsound.MB_OK)
                    m.events.put(("heard",text))
            except InterruptedError: m.events.put(("end","Cancelled."))
            except Exception as exc:
                if sending: m.events.put(("send_error",(token,str(exc)[:200])))
                else: m.events.put(("end",str(exc)[:200]))
        threading.Thread(target=work,daemon=True).start()

    def reset(self,msg):
        self.mode="idle"
        self.screen.place(in_=self.status,relx=1,x=-132,rely=.5,anchor="e")
        self.picture=None
        self.draft=""
        self.cancel.place_forget()
        self.btn.configure(text="Mic",bg=SEL,fg=FG)
        self.show("reply",msg)
        if self.pending:
            text,self.pending=self.pending,None
            self.reply(text)














