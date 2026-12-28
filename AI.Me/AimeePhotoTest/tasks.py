"""Task editor and progress view. Worker threads exchange messages with the Tk thread."""
import queue,threading,time
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog,filedialog
from plugins import discovery,desktop_agent,autopilot,awareness,task_plan as plan,task_engine as engine,guide as g
import look
from guide_panel import Marker,BG,CARD,TEXT,DIM,MINT,SEL,ON,font

class Tasks:
    def __init__(self,desk):
        self.desk=desk
        self.q=queue.Queue()
        self.job=self.runner=self.review_panel=None
        self.ticket=0
        self.controls=[]
        self.apps={}
        self.boxes={}
        self.progress=tk.StringVar(value='Desktop finds apps from Goal. No window selection needed. Agent uses the slots above.')
        w=self.w=tk.Toplevel(desk.w,bg=BG)
        self.marker=Marker(w)
        self.watching=False
        w.withdraw()
        w.title('AI.Me   /   Tasks')
        w.geometry(f'{look.scaled(660)}x{min(look.scaled(800),w.winfo_screenheight()-95)}+{max(8,w.winfo_screenwidth()-look.scaled(660)-44)}+36')
        w.minsize(535,555)
        w.protocol('WM_DELETE_WINDOW',self.close)
        w.bind('<Escape>',lambda _:self.stop())

        def band():
            row=tk.Frame(w,bg=BG)
            row.pack(fill='x',padx=16,pady=4)
            return row
        def caption(row,title,size=10):
            tk.Label(row,text=title,fg=MINT if size>10 else DIM,bg=BG,font=font(size,1)).pack(side='left')
        def button(row,title,fn,primary=False,active=False):
            b=look.Button(row,text=title,font=font(10,1),padx=11,pady=6,command=lambda:self.call(fn),
                          bg=MINT if primary else CARD,fg=ON if primary else TEXT)
            b.pack(side='right',padx=2)
            if not active:self.controls.append(b)
            return b

        row=band()
        caption(row,'Tasks',18)
        button(row,'Refresh windows',self.refresh)
        button(row,'Watch A',self.watch,True)
        button(row,'Example',lambda:self.replace(plan.EXAMPLE))
        row=band()
        caption(row,'01    Windows   /   Optional for Desktop   ·   + chooses a program')
        for pair in ('AB','CD'):
            row=band()
            for key in pair:
                caption(row,' '+key+' ')
                box=ttk.Combobox(row,state='readonly',font=font(10),width=19)
                box.pack(side='left',expand=True,fill='x',padx=2,ipady=3)
                self.boxes[key]=box
                btn=look.Button(row,text='+',bg=CARD,fg=MINT,padx=11,pady=6,
                              command=lambda k=key:self.call(lambda:self.pick(k)))
                btn.pack(side='left',padx=2)
                self.controls.append(btn)
        row=band()
        caption(row,'02    Goal')
        button(row,'Desktop',self.desktop,True)
        button(row,'Agent',lambda:self.run(agent=True))
        button(row,'Draft with Ollama',lambda:self.generate(True))
        button(row,'Inspect labels',lambda:self.generate(False))
        self.goal=look.Entry(w,bg=CARD,fg=TEXT,insertbackground=MINT,relief='flat',font=font(11))
        self.goal.pack(fill='x',padx=20)
        self.goal.bind('<Return>',lambda _:self.call(lambda:self.generate(True)) if not self.job else None)
        row=band()
        caption(row,'03    Editable steps')
        button(row,'Save',self.save)
        button(row,'Load',self.load)
        self.names=ttk.Combobox(row,state='readonly',width=17,font=font(10))
        self.names.pack(side='right',padx=5)
        self.editor=look.Text(w,wrap='none',height=7,font=font(11,mono=1),bg=CARD,fg=TEXT,
                            insertbackground=MINT,padx=10,pady=7,relief='flat',undo=True)
        self.editor.pack(fill='both',expand=True,padx=20,pady=(1,0))
        self.editor.tag_config('step',background=SEL)
        xbar=ttk.Scrollbar(w,orient='horizontal',command=self.editor.xview)
        self.editor.configure(xscrollcommand=xbar.set)
        xbar.pack(fill='x',padx=28,pady=(3,0))
        row=band()
        caption(row,'04    Activity')
        self.runbutton=button(row,'Review & run',self.run,True)
        button(row,'Auto',lambda:self.run(True))
        self.stopbutton=button(row,'Stop',self.stop,active=True)
        self.pausebutton=button(row,'Pause',self.pause,active=True)
        self.log=look.Text(w,scroll=True,wrap='word',height=5,font=font(10),bg=CARD,fg=TEXT,
                         padx=10,pady=6,relief='flat',state='disabled')
        self.log.pack(fill='both',expand=True,padx=20)
        tk.Label(w,textvariable=self.progress,bg=BG,fg=MINT,anchor='w',justify='left',
                 height=2,wraplength=510,font=font(10)).pack(fill='x',padx=20,pady=5)
        self.logline('Example syntax: A focus   /   A fill Notes = Hello   /   B wait Ready')
        self.busy(False)
        look.dress(w)
        w.after(75,self.poll)

    def call(self,fn):
        try:fn()
        except Exception as exc:self.progress.set(str(exc)[:155])

    def logline(self,text):
        self.log.configure(state='normal')
        self.log.insert('end',text+'\n')
        if int(self.log.index('end-1c').split('.')[0])>200:
            self.log.delete('1.0','3.0')
        self.log.see('end')
        self.log.configure(state='disabled')

    def open(self,goal=''):
        look.reveal(self.w)
        if self.job:return
        self.refresh()
        self.names.configure(values=sorted(plan.saved()))
        if goal:
            self.goal.delete(0,'end')
            self.goal.insert(0,goal)
        self.goal.focus_set()

    def close(self):
        self.stop()
        self.w.withdraw()

    def clear(self):
        self.close()
        self.goal.configure(state='normal')
        self.goal.delete(0,'end')
        self.editor.configure(state='normal')
        self.replace('')
        self.editor.edit_reset()
        self.log.configure(state='normal')
        self.log.delete('1.0','end')
        self.log.configure(state='disabled')
        self.apps.clear()
        self.targets=[]
        for box in self.boxes.values():
            box.set('')
            box.configure(values=())

    def refresh(self):
        old={k:self.targets[b.current()-1] for k,b in self.boxes.items() if b.current()>0}
        self.targets=g.choices()
        for k,box in self.boxes.items():
            box.configure(values=['— Unbound —']+[f"{j+1}  {v['title']}  ·  {v['pid']}" for j,v in enumerate(self.targets)])
            if box.current()<0 and k in self.apps and box.get().startswith('Launch / '):
                continue
            self.apps.pop(k,None)
            box.current(next((i for i,v in enumerate(self.targets,1) if k in old and
                              all(v[f]==old[k][f] for f in ('handle','pid','title'))),0))
        self.progress.set('Desktop finds apps from Goal. No window selection needed. Agent uses the slots above.')

    def pick(self,k):
        path=filedialog.askopenfilename(parent=self.w,title='Choose a trusted local application',filetypes=[('Windows application','*.exe')])
        if path:
            self.apps[k]=engine.app_binding(path)
            self.boxes[k].set('Launch / '+self.apps[k]['title'])
            self.progress.set(f'To start this app, begin its steps with {k} launch.')

    def bindings(self):
        bound={}
        for k,box in self.boxes.items():
            i=box.current()
            if i>0:bound[k]=self.targets[i-1]
            elif i<0 and k in self.apps and box.get().startswith('Launch / '):bound[k]=self.apps[k]
        if not bound:raise ValueError('Choose a target window first.')
        return bound

    def replace(self,text):
        self.editor.delete('1.0','end')
        self.editor.insert('1.0',text)

    def script(self):
        return '\n'.join(map(str,plan.parse(self.editor.get('1.0','end'))))

    def save(self):
        script=self.script()
        name=simpledialog.askstring('Save routine','Store these steps including literal text locally as:',parent=self.w)
        if not name:return
        name=name.strip()
        if name in plan.saved() and not messagebox.askyesno('Replace?',name,parent=self.w,default='no'):return
        plan.save(name,script)
        self.names.configure(values=sorted(plan.saved()))
        self.names.set(name)
        self.progress.set('Routine saved without window bindings or captured text.')

    def load(self):
        name=self.names.get()
        if not name:raise ValueError('Select a saved routine first.')
        self.replace(plan.saved()[name])
        self.progress.set('Review each step and bind its windows before running.')

    def busy(self,yes):
        state='disabled' if yes else 'normal'
        for widget in self.controls+[self.editor,self.goal]:widget.configure(state=state)
        for box in [*self.boxes.values(),self.names]:box.configure(state='disabled' if yes else 'readonly')
        self.pausebutton.configure(state='normal' if yes and self.runner else 'disabled',text='Pause')
        self.stopbutton.configure(state='normal' if yes else 'disabled')

    def generate(self,draft):
        if self.job:return
        goal=self.goal.get().strip()
        if draft and not goal:raise ValueError('Describe the task first.')
        targets=self.bindings()
        model=self.desk.c.model.get()[9:]
        self.ticket+=1
        tag=self.ticket
        self.job=stop=threading.Event()
        self.busy(True)
        self.progress.set('Inspecting control names locally…')
        def worker():
            try:
                labels={}
                for k,win in targets.items():
                    if stop.is_set():return
                    if 'exe' in win:labels[k]=['Launch'];continue
                    if g.api.IsIconic(win['handle']):labels[k]=['Minimized'];continue
                    items=engine.observe(win,stop)['items']
                    labels[k]=[f"{r['kind']}: {r['name'] or 'Unnamed field'}" for r in items]
                    self.q.put((tag,'log',k+'  /  '+('  ·  '.join(labels[k]) or 'No accessible controls')))
                if stop.is_set():return
                if draft:
                    self.q.put((tag,'status','Drafting locally with '+model+'…'))
                    script=plan.draft(model,goal,{k:[s[:80] for s in v[:40]] for k,v in labels.items()})
                    self.q.put((tag,'draft',script))
                else:self.q.put((tag,'finish','Labels are in Activity. No input sent.'))
            except Exception as exc:self.q.put((tag,'finish',str(exc)))
        threading.Thread(target=worker,daemon=True).start()

    def watch(self):
        if self.job:return
        win=self.bindings().get('A')
        if not win or 'exe' in win:raise ValueError('Bind A to an open window to watch it.')
        goal=self.goal.get().strip()
        model=self.desk.c.model.get()[9:]
        self.ticket+=1
        tag=self.ticket
        self.job=stop=threading.Event()
        self.marker.clear()
        self.watching=True
        self.busy(True)
        self.progress.set('Watching A locally  /  read only  /  Stop or Esc to end')
        def emit(kind,val):
            if not stop.is_set():self.q.put((tag,kind,val))
        def worker():
            try:awareness.watch(win,goal,model,stop,emit)
            except Exception as exc:emit('finish','Watch stopped. '+str(exc)[:150])
        threading.Thread(target=worker,daemon=True).start()

    def desktop(self):
        if self.job:return
        goal=self.goal.get().strip()
        if hasattr(self.desk,'website') and self.desk.website(goal):return
        if not goal:raise ValueError('Enter a goal such as “Open Calculator and maximize it”.')
        self.ticket+=1
        tag=self.ticket
        self.job=stop=threading.Event()
        self.busy(True)
        self.progress.set('Finding running windows and installed Windows apps locally…')
        def worker():
            try:
                selection=discovery.discover(goal,stop)
                if not stop.is_set():self.q.put((tag,'desktop',(goal,selection)))
            except Exception as exc:self.q.put((tag,'finish',str(exc)[:220]))
        threading.Thread(target=worker,daemon=True).start()

    def run(self,auto=False,agent=False,selection=None):
        if self.job:return
        script=self.goal.get().strip() if agent else self.script()
        wins=selection or self.bindings()
        self.ticket+=1
        tag=self.ticket
        def emit(kind,value):self.q.put((tag,kind,value))
        def approve(win,detail,stop):
            answer=queue.Queue()
            emit('confirm',(win,detail,answer))
            while not stop.is_set():
                try:return answer.get(timeout=.1)
                except queue.Empty:pass
            return False
        kind=desktop_agent.Desktop if selection else autopilot.Agent if agent else awareness.Auto if auto else engine.Run
        runner=kind(script,wins,self.desk.c.model.get()[9:],emit,approve)
        summary=runner.summary() if selection else '\n'.join(k+'  /  '+(v['exe'] if 'exe' in v else f"{v['title']}   (PID {v['pid']})") for k,v in wins.items())
        if auto:
            summary=('AUTO  /  Monitors target windows locally. Waits up to 25 seconds for each control, previews it and skips satisfied states. Only the steps below may run.\n\n'+summary)
        if agent:
            mode='DESKTOP  /  Opens or focuses these apps. Manual slots are ignored.' if selection else 'AGENT'
            summary=(mode+'\nOne goal, up to 24 steps. The editor will be replaced.\n\n'+summary+
                     '\n\nAllows the selected apps to launch, move or change focus, tab navigation, named checkbox and selection changes and filling empty fields from your goal. Ollama may choose a different route within these windows. Apps may change data or use the network.\n\nGoal')
            if not self.review(summary,script,runner):return
            self.replace('')
        else:
            if not self.review(summary,script):return
            self.replace(script)
        from plugins import memory
        self.history_goal=script
        memory.log('Task',script,'Approved to run')
        self.runner=runner
        if getattr(self.desk,'flight',None):self.w.withdraw()
        self.job=runner.stop
        self.busy(True)
        self.logline('—  Run started  —')
        threading.Thread(target=runner.execute,daemon=True).start()

    def review(self,summary,script,agent=None):
        panel=tk.Toplevel(self.w,bg=BG)
        panel.title('Authorize one agent goal' if agent else 'Review this run')
        panel.transient(self.w)
        panel.geometry('560x570' if agent else '540x450')
        answer=[]
        content=look.Text(panel,scroll=True,bg=CARD,fg=TEXT,font=font(11),wrap='word',padx=14,pady=12,relief='flat')
        content.pack(fill='both',expand=True,padx=12,pady=12)
        content.insert('end',summary+'\n\n'+'\n'.join(f'{i+1}.  {line}' for i,line in enumerate(script.splitlines())))
        content.configure(state='disabled')
        desktop=isinstance(agent,desktop_agent.Desktop)
        if desktop:
            note='Check app names and paths before starting. Clicks and transfers ask again. Esc stops future steps.'
        elif agent:
            tk.Label(panel,text='Optional one-use button permission, e.g. A click New',bg=BG,fg=MINT,font=font(10)).pack()
            permission=look.Entry(panel,bg=CARD,fg=TEXT,insertbackground=MINT,font=font(11))
            permission.pack(fill='x',padx=15,pady=5)
            note='Leave blank to confirm each click. Reads, transfers and some other actions still ask. Esc stops future steps.'
        else:
            note='Approves the listed actions once, including app launches and field changes. Some actions ask again. Esc stops future steps.'
        tk.Label(panel,text=note,wraplength=480,bg=BG,fg=TEXT,font=font(10)).pack()
        def accept():
            if agent and not desktop:
                try:agent.allow_button(permission.get())
                except ValueError as exc:
                    messagebox.showerror('Check button permission',str(exc),parent=panel)
                    return
            answer.append(True)
            panel.destroy()
        look.Button(panel,text='Run once',bg=MINT,fg=ON,command=accept).pack(side='right',padx=15,pady=10)
        look.Button(panel,text='Cancel',command=panel.destroy).pack(side='right')
        look.dress(panel)
        panel.bind('<Escape>',lambda e:panel.destroy())
        self.review_panel=panel
        panel.attributes('-topmost',True)
        panel.grab_set()
        try:self.w.wait_window(panel)
        finally:self.review_panel=None
        if not answer:self.progress.set('Cancelled before execution.')
        return bool(answer)

    def stop(self):
        if self.review_panel is not None:
            self.review_panel.destroy()
            return
        if self.job:
            self.marker.clear()
            self.job.set()
            if self.runner:self.progress.set('Stopping. Check the last target before retrying.')
            else:
                self.ticket+=1
                self.finish('Watch stopped.' if self.watching else 'Cancelled.')

    def pause(self):
        if not self.runner:return
        if self.runner.pause.is_set():
            self.runner.pause.clear()
            self.pausebutton.config(text='Pause')
        else:
            self.runner.pause.set()
            self.progress.set('Pause requested at next checkpoint.')
            self.pausebutton.config(text='Resume')

    def finish(self,text):
        if self.runner:
            from plugins import memory
            memory.log('Task result',self.history_goal,text)
        self.marker.clear()
        self.watching=False
        self.progress.set(text)
        self.logline(text)
        self.runner=self.job=None
        self.editor.tag_remove('step','1.0','end')
        self.busy(False)

    def poll(self):
        try:
            if self.job and g.api.GetAsyncKeyState(27)&0x8000:self.stop()
            while not self.q.empty():
                tag,kind,val=self.q.get_nowait()
                if tag!=self.ticket:continue
                if kind=='log':self.logline(val)
                elif kind in ('point','preview'):
                    self.marker.clear()
                    if val and self.job and not self.job.is_set():
                        win,row,verb=val[:3]
                        try:
                            label=verb.capitalize()+'  /  '+(row['name'] or row['kind'])
                            self.marker.mark(win,row,label)
                            self.progress.set(label)
                            if kind=='preview':val[3].set()
                        except Exception as exc:
                            self.progress.set(str(exc)[:140])
                            if kind=='preview':self.stop()
                elif kind=='desktop':
                    goal,selection=val
                    self.finish('Found '+str(len(selection))+' desktop target(s).')
                    if goal==self.goal.get().strip():
                        self.call(lambda:self.run(agent=True,selection=selection))
                elif kind=='route':
                    self.editor.configure(state='normal')
                    self.replace(val)
                    self.editor.configure(state='disabled')
                    self.logline('Agent updated the plan. Review progress above.')
                elif kind=='draft':
                    self.finish('Draft ready. Check each line against your request.')
                    self.replace(val)
                elif kind=='step':
                    i,line=val
                    self.history_step=line
                    self.editor.tag_remove('step','1.0','end')
                    self.editor.tag_add('step',f'{i+1}.0',f'{i+1}.end')
                    self.editor.see(f'{i+1}.0')
                    self.progress.set(f'Step {i+1} of {len(self.runner.steps)}  /  '+line.split()[1])
                elif kind=='ok':
                    from plugins import memory
                    memory.log('Task step',getattr(self,'history_step','Step'),val[1])
                    self.marker.clear()
                    self.logline(f'{val[0]+1}   {val[1]}')
                elif kind=='confirm':
                    win,detail,answer=val
                    answer.put(not self.job.is_set() and messagebox.askyesno('Allow this step?',win['title'][:140]+'\n\n'+detail,parent=self.w,default='no'))
                elif kind=='paused':
                    self.progress.set(val)
                    self.pausebutton.configure(text='Resume')
                elif kind in ('status','resumed'):self.progress.set(val)
                else:self.finish(val)
        finally:self.w.after(75,self.poll)

