"""Local notes, workflow feedback and Windows speech settings."""
import json
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

import client
from plugins import zonos,wake
import look
from look import BG,CARD,MINT,FG,SUB,SEL,ON,font
from plugins import memory


class Preferences:
    def __init__(self,desk):
        self.desk=desk
        w=self.w=tk.Toplevel(desk.w,bg=BG)
        w.title('Maistro   /   Settings')
        w.withdraw()
        w.geometry(f'{look.scaled(700)}x{look.scaled(690)}')
        w.minsize(560,520)
        w.bind('<Escape>',lambda _:w.destroy())
        self.status=tk.StringVar()
        self.label(w,'Settings',18,FG)
        tabs=self.tabs=ttk.Notebook(w)
        tabs.pack(fill='both',expand=True,padx=16,pady=6)
        style,voice,listen,notes,routes=[tk.Frame(tabs,bg=BG,padx=14,pady=10) for _ in range(5)]
        for frame,name in [(style,'Look'),(voice,'Voice'),(listen,'Wake word'),(notes,'Notes'),(routes,'Workflows')]:
            tabs.add(frame,text=name)
        self.label(w,self.status,10,MINT)
        self.look_page(style)
        self.label(voice,'Offline voice   /   Windows and Zonos AI',13)
        self.picker=ttk.Combobox(voice,state='disabled',font=font(11))
        self.picker.pack(fill='x',pady=8)
        self.picker.set('Checking installed voices…')
        self.label(voice,'Speed   /   0 is normal')
        name,rate=client.speech_options()
        self.rate=look.Slider(voice,-10,10)
        self.rate.set(rate)
        self.rate.pack(fill='x')
        self.sample=look.Entry(voice,bg=CARD,fg=FG,insertbackground=MINT,font=font(11),relief='flat')
        self.sample.insert(0,'Hello, I’m Maistro. What would you like to work on?')
        self.sample.pack(fill='x',pady=12)
        bar=self.bar(voice)
        self.button(bar,'Preview',self.preview)
        self.button(bar,'Stop',desk.mic.audio.stop)
        self.button(bar,'Save voice',self.save_voice,True)
        self.label(voice,'Zonos voices run on this PC. The first preview may take longer to load. Save applies the voice to both faces.')
        listener=getattr(desk.c,'wake',None)
        self.label(listen,'Hands-free activation',13)
        self.enable_wake=tk.BooleanVar(value=bool(listener and listener.enabled))
        look.Switch(listen,'Listen while Maistro is idle',self.enable_wake,fg=MINT,size=11).pack(anchor='w',padx=10,pady=5)
        self.label(listen,'Choose a phrase or type your own. Two or three distinct words work best.')
        self.phrase=ttk.Combobox(listen,values=['Hey Maestro','Hey Jarvis','Hello Atlas','Hey Amy'],font=font(12))
        self.phrase.set(listener.phrase if listener else wake.DEFAULT)
        self.phrase.pack(fill='x',pady=7)
        bar=self.bar(listen)
        self.button(bar,'Save wake settings',self.save_wake,True)
        self.button(bar,'Turn off',self.disable_wake)
        self.label(listen,'When enabled, your selected microphone listens locally while the companion runs. Say the phrase, pause for the chime, then ask one question. Wake listening pauses during speech and tasks. The setting persists after restart.')
        self.label(listen,'Mute silences spoken replies. Turn off wake listening here to stop the idle microphone. Live conversation and playback interruption are separate controls.')
        self.enabled=tk.BooleanVar(value=memory.setting('enabled','1')=='1')
        self.toggle(notes)
        self.label(notes,'Save preferences and facts for local chat. Do not add passwords or other secrets.')
        self.note=look.Entry(notes,bg=CARD,fg=FG,insertbackground=MINT,font=font(11),relief='flat')
        self.note.pack(fill='x',pady=6)
        self.note.bind('<Return>',lambda _:self.call(self.add))
        bar=self.bar(notes)
        self.button(bar,'Remember',self.add,True)
        self.button(bar,'Forget selected',lambda:self.remove('notes'))
        self.button(bar,'Clear all memory',self.clear)
        self.notes=self.listbox(notes)
        self.toggle(routes)
        self.label(routes,'Agent and Desktop learn after execution. Mark a wrong result to block that plan on the same goal.')
        bar=self.bar(routes)
        self.button(bar,'Refresh',self.refresh)
        self.button(bar,'Mark wrong',lambda:self.remove('reject'))
        self.button(bar,'Forget selected',lambda:self.remove('routes'))
        self.routes=self.listbox(routes)
        self.routes.bind('<<ListboxSelect>>',lambda _:self.show_steps())
        self.detail=look.Text(routes,bg=CARD,fg=FG,relief='flat',height=5,font=font(10,mono=1),state='disabled')
        self.detail.pack(fill='both',expand=True,pady=4)
        history=tk.Frame(tabs,bg=BG,padx=14,pady=10)
        tabs.add(history,text='History')
        self.toggle(history)
        self.label(history,'Saved on this PC until deleted. Chat Clear leaves history intact.')
        self.filter=look.Entry(history,bg=CARD,fg=FG,insertbackground=MINT,font=font(11))
        self.filter.pack(fill='x',pady=5)
        self.filter.bind('<Return>',lambda e:self.load_history())
        bar=self.bar(history)
        self.button(bar,'Search / latest',self.load_history)
        self.button(bar,'Older',lambda:self.load_history(True))
        self.button(bar,'Forget selected',self.drop_event)
        self.button(bar,'Clear all memory',self.clear)
        self.events=self.listbox(history)
        self.events.bind('<<ListboxSelect>>',lambda _:self.show_event())
        self.event_detail=look.Text(history,scroll=True,font=font(10),height=7,bg=CARD,fg=FG,wrap='word',state='disabled')
        self.event_detail.pack(fill='both',expand=True)
        self.refresh()
        look.dress(w)
        result=queue.Queue()
        def worker():
            try:result.put(client.installed_voices())
            except Exception:result.put([])
        def poll():
            if result.empty():
                w.after(80,poll)
                return
            choices=['Windows default']+result.get()+list(zonos.voices())
            self.picker.configure(values=choices,state='readonly')
            self.picker.current(choices.index(name) if name in choices else 0)
            if len(choices)==1:self.status.set('Only the system default is available.')
        threading.Thread(target=worker,daemon=True).start()
        w.after(80,poll)

    def show(self,page=''):
        if page:self.tabs.select(next(t for t in self.tabs.tabs() if self.tabs.tab(t,'text')==page))
        look.reveal(self.w)

    def look_page(self,parent):
        """Every choice applies at once to all open windows."""
        self.look={k:tk.StringVar(value=look.now[k]) for k in ('theme','font','size','glass')}
        self.moving=tk.BooleanVar(value=bool(look.now['motion']))
        def pick(name):return lambda:self.call(lambda:self.restyle(**{name:self.look[name].get()}))
        def grid(name,values,columns,**extra):
            box=tk.Frame(parent,bg=BG)
            box.pack(fill='x',padx=6)
            for i,v in enumerate(values):
                more={k:fn(v) for k,fn in extra.items()}
                look.Choice(box,self.look[name],v,text=v.replace(' Variable Text',' Soft'),command=pick(name),padx=6,**more).grid(
                    row=i//columns,column=i%columns,sticky='ew',padx=3,pady=3)
            for c in range(columns):box.columnconfigure(c,weight=1,uniform='c')
        def title(text):self.label(parent,text,11,MINT)
        title('Theme')
        grid('theme',look.THEMES,4,swatch=lambda v:look.THEMES[v],font=lambda v:font(10,1),pady=lambda v:11)
        title('Font')
        # Each name is written in its own font.
        grid('font',look.installed(),4,font=lambda v:font(10,family=v))
        def line(text):
            row=tk.Frame(parent,bg=BG)
            row.pack(fill='x',padx=10,pady=3)
            tk.Label(row,text=text,font=font(10,1),bg=BG,fg=SUB,width=13,anchor='w').pack(side='left')
            return row
        for text,name,values in (('Text size','size',look.SIZES),('Window glass','glass',look.GLASS)):
            row=line(text)
            for v in values:look.Choice(row,self.look[name],v,text=v,command=pick(name)).pack(side='left',padx=3)
        self.sliders={}
        for text,name,top,unit in (('See-through','clarity',100,'%'),('Corners','corners',24,'')):
            bar=self.sliders[name]=look.Slider(line(text),0,top,show=lambda v,u=unit:f'{v}{u}',
                command=lambda v,n=name:self.drag(n,v),done=lambda v,n=name:self.call(lambda:self.restyle(**{n:v})))
            bar.set(look.now[name])
            bar.pack(side='left',fill='x',expand=True)
        row=line('Animations')
        look.Switch(row,'Fades, glows and smooth resizing',self.moving,lambda:self.call(lambda:self.restyle(motion=int(self.moving.get())))).pack(side='left',padx=3)
        look.Button(row,text='Reset look',command=lambda:self.call(lambda:self.restyle(**look.DEFAULTS))).pack(side='right')

    def drag(self,name,value):
        # Preview while dragging, a few times a second. The final value is saved on release.
        if getattr(self,'later',None):return
        def apply():
            self.later=None
            look.change(save=False,**{name:self.sliders[name].get()})
        self.later=self.w.after(60,apply)

    def restyle(self,**values):
        look.change(**values)
        for k,v in self.look.items():v.set(look.now[k])
        for k,s in self.sliders.items():s.set(look.now[k])
        if self.moving.get()!=bool(look.now['motion']):self.moving.set(bool(look.now['motion']))
        self.status.set('Look saved.')

    def label(self,parent,text,size=10,color=SUB):
        args={'textvariable':text} if isinstance(text,tk.Variable) else {'text':text}
        tk.Label(parent,**args,font=font(size),bg=BG,fg=color,anchor='w',
                 justify='left',wraplength=look.scaled(600)).pack(fill='x',padx=10,pady=5)

    def bar(self,parent):
        row=tk.Frame(parent,bg=BG)
        row.pack(fill='x',pady=4)
        return row

    def call(self,fn):
        try:fn()
        except Exception as exc:self.status.set(str(exc)[:110])

    def button(self,parent,text,fn,primary=False):
        look.Button(parent,text=text,command=lambda:self.call(fn),bg=MINT if primary else CARD,
                    fg=ON if primary else FG,font=font(10,1)).pack(side='left',padx=3)

    def listbox(self,parent):
        box=look.Listbox(parent,bg=CARD,fg=FG,font=font(10),selectbackground=SEL,selectforeground=FG,
                       exportselection=False,highlightthickness=0,height=5)
        box.pack(fill='both',expand=True,pady=6)
        return box

    def toggle(self,parent):
        look.Switch(parent,'Remember chat, actions, notes and workflows locally',self.enabled,lambda:self.call(self.change),MINT).pack(anchor='w',padx=10,pady=3)

    def change(self):
        memory.configure(enabled=int(self.enabled.get()))
        self.status.set('Memory on.' if self.enabled.get() else 'Memory paused. Existing entries kept.')

    def save_wake(self):
        self.desk.c.wake.apply(self.phrase.get(),self.enable_wake.get())
        self.status.set('Wake enabled. Wait for the chime after your phrase.' if self.enable_wake.get() else 'Idle listening off.')

    def disable_wake(self):
        self.enable_wake.set(False)
        self.phrase.set(self.desk.c.wake.phrase)
        self.save_wake()

    def selection(self):
        if self.picker.current()<0:raise ValueError('Wait for the voice list.')
        return (self.picker.get() if self.picker.current() else '',self.rate.get())

    def preview(self):
        mic=self.desk.mic
        if mic.mode!='idle' or self.desk.c.live:
            raise ValueError('End the current conversation before previewing.')
        sample=self.sample.get().strip()
        if not sample:raise ValueError('Enter a sample first.')
        mic.audio.play(sample[:400],'Windows',preview=self.selection())

    def save_voice(self):
        name,rate=self.selection()
        memory.configure(voice=name,rate=rate)
        self.desk.mic.audio.warm()
        self.status.set('Saved '+self.picker.get()+' for AI.Me and Maistro.')

    def load_history(self,older=False):
        cursor=self.rows[-1]['id'] if older and self.rows else None
        rows=memory.history(self.filter.get(),cursor)
        if older and not rows:
            self.status.set('No older matches.')
            return
        self.rows=rows
        self.events.delete(0,'end')
        for row in rows:
            date=datetime.fromtimestamp(row['updated']).strftime('%Y-%m-%d %H:%M')
            self.events.insert('end',date+'   '+row['kind']+'   '+' '.join(row['body'].split())[:100])
        self.show_event()

    def show_event(self):
        box=self.event_detail
        box.configure(state='normal')
        box.delete('1.0','end')
        if self.events.curselection():
            row=self.rows[self.events.curselection()[0]]
            box.insert('end',row['body']+'\n\n'+row['result'])
        box.configure(state='disabled')

    def drop_event(self):
        if not self.events.curselection():raise ValueError('Select an event first.')
        memory.forget('activity',self.rows[self.events.curselection()[0]]['id'])
        self.load_history()

    def refresh(self):
        self.load_history()
        self.items=memory.entries('notes')
        self.plans=memory.entries('routes')
        self.notes.delete(0,'end')
        self.routes.delete(0,'end')
        for n in self.items:self.notes.insert('end',n['body'])
        for r in self.plans:
            stamp=datetime.fromtimestamp(r['updated']).strftime('%b %d %H:%M')
            self.routes.insert('end',f"{stamp}   {r['app']}   ·   {r['result']}   ·   {r['good']} OK / {r['bad']} missed")
        self.show_steps()

    def show_steps(self):
        self.detail.configure(state='normal')
        self.detail.delete('1.0','end')
        if self.routes.curselection():
            row=self.plans[self.routes.curselection()[0]]
            self.detail.insert('end',memory.display(json.loads(row['steps'])))
        self.detail.configure(state='disabled')

    def add(self):
        memory.remember(self.note.get())
        self.note.delete(0,'end')
        self.refresh()
        self.status.set('Note saved locally.')

    def remove(self,kind):
        notes=kind=='notes'
        selected=(self.notes if notes else self.routes).curselection()
        if not selected:raise ValueError('Select an entry first.')
        item=(self.items if notes else self.plans)[selected[0]]
        if kind=='reject' and item['result']!='verified':
            raise ValueError('This route is already excluded from reuse.')
        memory.forget(kind,item['id' if notes else 'key'])
        self.refresh()
        self.status.set('Route rejected.' if kind=='reject' else 'Entry removed.')

    def clear(self):
        if messagebox.askyesno('Clear local memory?','Delete all history, notes and learned workflows? Saved routines and voice settings will stay.',parent=self.w,default='no'):
            memory.forget('all')
            self.refresh()
            self.status.set('History, notes and learned workflows removed.')

