"""A shared view over the companion's single, in-memory session."""
import time
import tkinter as tk
from tkinter import ttk
import motion
from plugins import memory

import look
from look import BG,CARD,EDGE,MINT,FG,SUB,SEL,ON,font

class Desk:
    def __init__(self, mic):
        self.mic, self.c = mic, mic.features
        w = self.w = tk.Toplevel(mic.root, bg=BG)
        w.withdraw()
        w.title('AI.Me   /   Maistro')
        w.geometry(f'{look.scaled(570)}x{look.scaled(690)}+60+50')
        w.minsize(480,470)
        w.protocol('WM_DELETE_WINDOW', w.withdraw)
        w.bind('<Escape>', lambda e:self.stop())
        def row(gap=5):
            f = tk.Frame(w,bg=BG)
            f.pack(fill='x',padx=20,pady=gap)
            return f
        def button(parent, title, command, side='left', primary=False):
            b=look.Button(parent,text=title,command=command,font=font(10,1),padx=13,
                          bg=MINT if primary else CARD,fg=ON if primary else FG)
            b.pack(side=side,padx=3)
            return b
        self.flight=None
        self.settings=None
        self.guide=None
        self.tasks=None
        head=row(12)
        tk.Label(head,text='AI.Me',font=font(22,1),bg=BG,fg=FG).pack(side='left')
        dot=tk.Label(head,text='  ●',font=font(9,1),fg=MINT,bg=BG)
        dot.pack(side='left')
        look.pulse(dot,lambda:self.mic.mode!='idle' or self.c.live)
        tk.Label(head,text='LOCAL',font=font(9,1),fg=SUB,bg=BG).pack(side='left')
        self.flybtn=button(head,'Skydive',self.fly,'right',True)
        self.head=head
        button(head,'Look',lambda:self.preferences('Look'),'right')
        # Shown while something loads. Skydive stays locked until it is done.
        self.gate=tk.Frame(w,bg=BG)
        self.gatetext=tk.Label(self.gate,bg=BG,fg=MINT,anchor='w',justify='left',font=font(10,1),wraplength=look.scaled(520))
        self.gatetext.pack(fill='x')
        self.gatebar=look.Progress(self.gate)
        self.gatebar.pack(fill='x',pady=(5,3))
        self.gate_until=self.nudged=0
        places=row()
        button(places,'Guide',self.open_guide)
        button(places,'Tasks',self.open_tasks)
        button(places,'Memory and voice',self.preferences)
        from mic_picker import choose
        button(places,'Test dictation',lambda:choose(mic))
        self.picker=ttk.Combobox(w,textvariable=self.c.model,state='readonly',font=font(11))
        self.picker.pack(fill='x',padx=22,pady=5)
        face=row()
        for key,label in [('portrait','AI.Me portrait'),('orb','Maistro sphere')]:
            look.Choice(face,self.c.face,key,text=label,font=font(10,1),
                        command=lambda k=key:motion.select(k)).pack(side='left',padx=3)
        button(face,'Refresh',self.refresh,'right')
        # Bottom rows are packed first, so a small window shortens the conversation instead of hiding the buttons.
        self.shortcut=tk.Label(w,font=font(9),fg=SUB,bg=BG,wraplength=look.scaled(530))
        self.shortcut.pack(side='bottom',pady=(2,12))
        bar=tk.Frame(w,bg=BG)
        bar.pack(side='bottom',fill='x',padx=20,pady=5)
        self.micbtn=button(bar,'Mic',mic.press)
        button(bar,'Live',self.c.toggle_live)
        button(bar,'Screen',mic.capture)
        button(bar,'Stop',self.stop)
        button(bar,'Clear',self.clear,'right')
        ask=tk.Frame(w,bg=BG)
        ask.pack(side='bottom',fill='x',padx=20,pady=5)
        button(ask,'Send',self.submit,'right',True)
        self.entry=look.Entry(ask,bg=CARD,fg=FG,insertbackground=MINT,font=font(12),padx=14,pady=9)
        self.entry.pack(fill='x',padx=(3,4))
        self.entry.bind('<Return>',self.submit)
        self.ready=tk.Label(w,bg=BG,fg=MINT,anchor='w',font=font(9))
        self.ready.pack(side='bottom',fill='x',padx=24)
        self.state=tk.Label(w,bg=BG,fg=SUB,anchor='w',font=font(10))
        self.state.pack(side='bottom',fill='x',padx=24)
        self.log=look.Text(w,scroll=True,bg=CARD,fg=FG,wrap='word',padx=16,pady=12,spacing2=2,
                           height=5,font=font(11),state='disabled',selectbackground=SEL,selectforeground=FG)
        self.log.pack(fill='both',expand=True,padx=22,pady=8)
        for tag,shade in [('You',SUB),('AI.Me',MINT),('Session',look.WARNTEXT if not look.light() else SUB)]:
            self.log.tag_config(tag,foreground=shade,font=font(10,1),spacing1=7)
        self.note('Type a question, or use Mic to review a voice draft. Look changes the theme, font, glass and animations. Memory and voice lets you search or pause local history. Screen previews an image. Guide points to controls. Tasks builds reviewed routines.')
        look.dress(w)
        self.tick()

    def refresh(self):
        self.c.refresh()
        again=getattr(self.mic,'load_model',None)
        if callable(again):again()

    def locked(self):
        """True while Skydive must wait. Moves the loading bar."""
        from loading import Loading
        load=getattr(self.mic,'loading',None)
        if not isinstance(load,Loading):return False
        locked=load.update().locked
        now=time.monotonic()
        if locked:self.gate_until=now+(9 if load.broken else 3)
        elif load.broken and self.gate_until:self.gate_until=max(self.gate_until,now+1)     # Stays until it is fixed.
        show=locked or now<self.gate_until
        if show:
            self.gatebar.set(load.fraction)
            self.gatetext.config(text=('Skydive opens when this is done.  ' if locked and now<self.nudged else '')+load.text)
        if show!=bool(self.gate.winfo_manager()):
            if show:self.gate.pack(fill='x',padx=24,pady=(0,6),after=self.head)
            else:self.gate.pack_forget()
        want='disabled' if locked else 'normal'
        if self.flybtn['state']!=want:self.flybtn.config(state=want)
        return locked

    def tick(self):
        locked=self.locked()
        mode=self.mic.mode
        state={'send':'Waiting for Ollama…','thinking':'Waiting for Ollama…',
               'review':'Review voice draft on companion. Send to confirm.',
               'listen':'Listening…','idle':'Ready','preview':'Review the screen preview'}.get(mode,mode)
        if self.c.live: state=('Wake request' if self.c.single else 'Live conversation')+'  /  '+state
        elif self.c.wake.enabled and mode=='idle':
            state=self.c.wake.error or ('Wake listening  /  '+self.c.wake.phrase if self.c.wake.proc else 'Wake paused')
        if self.c.watch.get(): state+='  ·  Live View on'
        if mode=='idle' and self.c.model.get().endswith('0.8b'):
            state+='  ·  Fast model. Check factual answers.'
        import neural_mic
        statuses=[neural_mic.status(),getattr(self.mic,'model_status',''),getattr(self.mic.audio,'voice_status','')]
        self.ready.config(text='' if locked else '  ·  '.join(s for s in statuses if isinstance(s,str) and s))
        self.state.config(text=state)
        hint='Mic  /  '+self.mic.key if self.mic.key else 'Mic button'
        if self.mic.sky_key:hint+='   ·   Skydive  /  '+self.mic.sky_key
        self.shortcut.config(text=hint+'   ·   Esc stops a turn   ·   Right-click companion to exit')
        self.micbtn.config(text='Discard' if mode=='review' else 'Mic',
                           command=self.mic.abort if mode=='review' else self.mic.press)
        self.picker.config(state='readonly' if mode=='idle' and not self.c.live and self.c.on('providers') else 'disabled')
        self.w.after(180,self.tick)

    def open(self):
        look.reveal(self.w)
        self.entry.focus_set()

    def models(self,names):
        self.picker.config(values=['Ollama / '+n for n in names])

    def write(self,who,text):
        self.log.config(state='normal')
        self.log.insert('end',who+'\n',who)
        # New words fade in from the card colour.
        self.log.tag_remove('new','1.0','end')
        self.log.insert('end',text+'\n\n','new')
        if look.now['motion']:
            look.tween(self.log,260,lambda t:self.log.tag_config('new',foreground=look.mix(look.color(CARD),look.color(FG),t)),
                       lambda:self.log.tag_config('new',foreground=''),slot='new')
        self.log.see('end')
        self.log.config(state='disabled')

    def retry(self,text):
        if not self.entry.get():
            self.entry.insert(0,text)

    def note(self,text):
        self.write('Session',text)

    def exchange(self,text,answer):
        if memory.log('Chat',text,answer) is False:self.note('Local history could not be saved.')
        self.write('You',text)
        self.write('AI.Me',answer)

    def toggle_fly(self):
        """Shortcut: start Skydive, stop what it is doing, or wake it again."""
        f=self.flight
        if not f:self.fly()
        elif f.voice or f.job:f.stop()
        else:f.listen()

    def fly(self,request=''):
        if self.flight:
            self.flight.w.lift()
            if request:self.flight.ask(request)
            return
        if not request and self.locked():
            # The shortcut, the menu and typing "skydive" wait too.
            self.nudged=time.monotonic()+4
            self.open()
            return
        if self.tasks and self.tasks.job:
            self.note('Stop the current task before starting Skydive.')
            return
        from flight import Flight
        self.stop()
        self.flight=Flight(self,request)
        if not request:self.w.withdraw()

    def preferences(self,page='Voice'):
        from preferences import Preferences
        if self.settings is None or not self.settings.w.winfo_exists():
            self.settings=Preferences(self)
        self.settings.show(page)

    def open_tasks(self,goal='',desktop=False):
        if self.tasks is None:
            from tasks import Tasks
            self.tasks=Tasks(self)
        if self.guide:self.guide.close()
        self.tasks.open(goal)
        if desktop and goal and not self.tasks.job:self.tasks.call(self.tasks.desktop)

    def open_guide(self,question=''):
        if self.guide is None:
            from guide_panel import Guide
            self.guide=Guide(self)
        self.guide.open(question)

    def cancel_web(self):
        if getattr(self,'web_stop',None):
            self.web_stop.set()
            self.web_stop=None

    def website(self,text):
        import time,queue,threading
        from plugins import websites
        req=websites.parse(text,websites.current(self))
        if not req:return False
        if req.query and (len(req.query)>500 or not req.query.isprintable()):
            self.web_status='Please use a single search of up to 500 characters.'
            self.note(self.web_status)
            return True
        if self.c.live:self.c.end_live()
        if self.mic.mode=='listen':self.mic.reset('Browser request')
        now=time.monotonic()
        key=(req.site,req.query.casefold(),req.fresh)
        prior=getattr(self,'web_last',None)
        if prior and prior[0]==key and now-prior[1]<6:
            self.web_status='Already requested '+req.site+'.'
            return True
        if getattr(self,'web_stop',None):
            self.web_status='Browser busy. Stop or wait for the previous request.'
            return True
        self.web_last=(key,now)
        old=websites.current(self)
        self.web_context=req.site
        if old!=req.site or req.fresh:self.web_window=None
        if req.fresh:
            try:
                if req.browser:websites.launch(req.url,req.browser)
                elif req.site=='youtube':websites.open_youtube()
                else:websites.os.startfile(req.url)
                self.web_status='Requested '+req.site+' in your default browser.'
                if hasattr(self,'w'):
                    def remember():
                        if self.web_last!=(key,now):return
                        from plugins import guide
                        try:w=guide.identity(guide.api.GetForegroundWindow())
                        except RuntimeError:return
                        if websites.matches(req,w):self.web_window=(w['handle'],w['pid'])
                    for delay in (450,1200,2600):self.w.after(delay,remember)
            except (OSError,RuntimeError):
                self.web_context=self.web_last=None
                self.web_status='Could not open '+req.site+'. Check your default browser.'
        else:
            self.web_stop=stop=threading.Event()
            result=queue.Queue()
            self.web_status='Finding '+req.site+'…'
            remembered=getattr(self,'web_window',None)
            def worker():
                try:result.put(websites.navigate(req,remembered,stop))
                except Exception as exc:result.put(str(exc)[:170])
            def finish():
                if self.web_stop is not stop:return
                if result.empty():
                    self.w.after(80,finish)
                    return
                self.web_stop=None
                self.web_status=result.get()
                if not self.web_status.startswith(('Verified','Submitted','Focused','Requested')):
                    self.web_last=None
                else:
                    from plugins import guide
                    try:active=guide.identity(guide.api.GetForegroundWindow())
                    except RuntimeError:active=None
                    if active and websites.matches(req,active):self.web_window=(active['handle'],active['pid'])
                memory.log('Browser',text,self.web_status,req.site if self.web_last else '')
                self.note(self.web_status)
                if self.flight:self.flight.caption.set(self.web_status)
            threading.Thread(target=worker,daemon=True).start()
            self.w.after(80,finish)
        if req.fresh:memory.log('Browser',text,self.web_status,req.site if self.web_last else '')
        else:memory.log('Browser request',text,'Started')
        self.note(self.web_status)
        return True

    def submit(self,event=None):
        m=self.mic
        if m.mode=='review':
            m.press()
            return
        if m.mode!='idle' or self.c.live:
            self.w.bell()
            return
        text=self.entry.get().strip()
        if not text:return
        if len(text)>4000:
            self.note('Please shorten the message to 4,000 characters.')
            return
        self.entry.delete(0,'end')
        from plugins import task_plan,screen_context
        if text.casefold().strip(' .!') in ('skydive','start skydive','open skydive'):
            self.fly()
            return
        if self.website(text):return
        goal=task_plan.app_goal(text)
        from plugins import pilot
        if goal and pilot.wants(text):
            self.write('You',text)
            self.fly(goal)          # Same live actions as Skydive, with the microphone off.
            return
        if goal:
            self.open_tasks(goal,desktop=True)
            return
        if screen_context.requested(text) and task_plan.request(text) is None:
            m.capture(text)
            return
        task=task_plan.request(text)
        if task is not None:
            self.open_tasks(task,desktop=task_plan.desktop_request(text))
            return
        from plugins.guide import guide_request
        goal=guide_request(text)
        if goal is not None:
            self.open_guide(goal)
            return
        m.draft=text
        m.mode='review'
        m.press()

    def stop(self):
        self.cancel_web()
        if self.flight:self.flight.stop()
        if self.tasks:self.tasks.stop()
        if self.guide:self.guide.cancel()
        self.mic.pending=None
        self.mic.audio.stop()
        if self.c.live:self.c.end_live()
        elif self.mic.mode in ('send','listen','review'):self.mic.abort()

    def clear(self):
        if self.tasks:self.tasks.clear()
        if self.guide:self.guide.close()
        self.stop()
        self.c.history.clear()
        self.web_context=self.web_last=self.web_window=None
        self.entry.delete(0,'end')
        self.log.config(state='normal')
        self.log.delete('1.0','end')
        self.log.config(state='disabled')
        self.mic.show("reply","Conversation cleared.")
        self.note("Chat cleared. Saved history is in Memory and voice.")

