"""Local guide. One selected window, one observation and at most one reviewed input."""
import ctypes as ct
from ctypes import wintypes as wt
import queue, threading, time
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from plugins import guide as g

import look
from look import BG,CARD,MINT,SEL,ON,FG as TEXT,SUB as DIM,font
api=g.api
api.SetWindowPos.argtypes=[wt.HWND,wt.HWND,ct.c_int,ct.c_int,ct.c_int,ct.c_int,ct.c_uint]
api.GetWindowLongW.argtypes=[wt.HWND,ct.c_int]
api.SetWindowLongW.argtypes=[wt.HWND,ct.c_int,ct.c_long]

class Marker:
    """One click-through, no-activate marker. Only the Tk thread may change it."""
    def __init__(self,parent):
        self.parent=parent
        self.layer=None
        self.timer=None

    def clear(self):
        if self.timer:self.parent.after_cancel(self.timer)
        if self.layer:self.layer.destroy()
        self.layer=self.timer=None

    def mark(self,win,row,caption=None,style='box',color=MINT):
        self.clear()
        g.valid(win)
        if not g.visible(win,row):raise RuntimeError('Target covered. Move the guide aside or focus the window.')
        x,y,w,h=map(int,row['box'].split(','))
        if min(w,h)<1 or max(w,h)>10000:raise RuntimeError('Invalid target rectangle.')
        top=self.layer=tk.Toplevel(self.parent)
        top.withdraw()
        top.overrideredirect(True)
        top.attributes('-transparentcolor','#ff00ff')
        pad=32 if caption else 0
        above=pad if y>=pad+8 else 0
        width_px=max(w+14,210 if caption else 0)
        top.geometry(f'{width_px}x{h+14+pad}+0+0')
        canvas=tk.Canvas(top,bg='#ff00ff',highlightthickness=0,bd=0)
        canvas.pack(fill='both',expand=True)
        color=look.color(color)
        for width,ink in [(6,look.color(BG)),(3,color)]:
            if style=='circle':canvas.create_oval(3,3+above,w+11,h+11+above,outline=ink,width=width)
            elif style=='underline':canvas.create_line(4,h+10+above,w+10,h+10+above,fill=ink,width=width+1)
            else:look.outline(canvas,4,4+above,w+10,h+10+above,min(look.now['corners'],10),outline=ink,width=width)
        top.update_idletasks()
        handle=api.GetAncestor(top.winfo_id(),2)
        style=api.GetWindowLongW(handle,-20)
        api.SetWindowLongW(handle,-20,style|0x80000|0x20|0x08000000|0x80)
        top.deiconify()
        top.update_idletasks()
        api.SetWindowPos(handle,-1,x-7,y-7-above,width_px,h+14+pad,0x0010|0x0040)
        if caption:
            base=0 if above else h+14
            look.outline(canvas,1,base+1,208,base+28,look.radius(27),fill=look.color(BG),outline=look.color(MINT))
            canvas.create_text(10,base+14,text=caption[:25],anchor='w',fill=look.color(TEXT),font=font(10,1))
            # OpenSky overlay.ts pulse, 600 ms with an expanding ring.
            start=time.monotonic()
            def pulse():
                p=min(1,(time.monotonic()-start)/.6)
                canvas.delete('pulse')
                if p<1:
                    cx,cy=7+w/2,above+7+h/2
                    radius=8+28*p
                    canvas.create_oval(cx-radius,cy-radius,cx+radius,cy+radius,
                                       outline='#ff3b6b',width=max(1,round(3*(1-p))),tags='pulse')
                    canvas.after(30,pulse)
            pulse()
        self.timer=self.parent.after(6000,self.clear)

class Guide:
    def __init__(self,desk):
        self.desk=desk
        self.snap=None
        self.epoch=0
        self.job=None
        self.targets=[]
        self.results=queue.Queue()
        w=self.w=tk.Toplevel(desk.w,bg=BG)
        w.withdraw()
        w.title('Maistro   /   Desktop guide')
        w.geometry(f'{look.scaled(500)}x{look.scaled(660)}+{max(20,w.winfo_screenwidth()-830)}+38')
        w.minsize(455,545)
        self.marker=Marker(w)
        w.protocol('WM_DELETE_WINDOW',self.close)
        w.bind('<Escape>',lambda e:self.cancel())
        def row():
            f=tk.Frame(w,bg=BG)
            f.pack(fill='x',padx=16,pady=5)
            return f
        def button(f,title,cmd,accent=False):
            b=look.Button(f,text=title,command=self.wrap(cmd),font=font(10,1),padx=9,
                          bg=MINT if accent else CARD,fg=ON if accent else TEXT)
            b.pack(side='left',fill='x',expand=True,padx=2)
            return b
        def label(f,title,color=DIM,size=10):
            tk.Label(f,text=title,font=font(size,1),fg=color,bg=BG,anchor='w').pack(fill='x')
        label(row(),'Desktop guide     /     Local only',MINT,15)
        label(row(),'1    Select a window')
        f=row()
        self.pick=ttk.Combobox(f,state='readonly',width=33,font=font(10))
        self.pick.pack(side='left',fill='x',expand=True,padx=2,ipady=4)
        self.pick.bind('<<ComboboxSelected>>',lambda e:self.reset())
        button(f,'Refresh',self.refresh)
        f=row()
        for action in ['Focus','Minimize','Maximize','Restore']:
            button(f,action,lambda verb=action:self.window_action(verb))
        f=row()
        button(f,'Scan controls',lambda:self.scan(False),True)
        button(f,'Read visible text',lambda:self.scan(True))
        label(row(),'2    Ask a question or select a row to highlight')
        self.query=look.Entry(w,font=font(11),bg=CARD,fg=TEXT,insertbackground=MINT,relief='flat')
        self.query.pack(fill='x',padx=18)
        self.query.bind('<Return>',lambda e:self.wrap(self.find)())
        f=row()
        button(f,'Find on screen',self.find)
        button(f,'Explain',self.explain)
        self.list=look.Listbox(w,relief='flat',activestyle='none',exportselection=False,
                             font=font(10),height=6,bg=CARD,fg=TEXT,selectbackground=SEL,
                             selectforeground=TEXT,highlightthickness=0)
        scroll=ttk.Scrollbar(w,orient='horizontal',command=self.list.xview)
        self.list.config(xscrollcommand=scroll.set)
        self.list.pack(fill='both',expand=True,padx=18,pady=(5,0))
        scroll.pack(fill='x',padx=26,pady=(3,0))
        self.list.bind('<<ListboxSelect>>',lambda e:self.wrap(self.highlight)())
        self.status=tk.StringVar()
        tk.Label(w,textvariable=self.status,font=font(10),fg=TEXT,anchor='w',justify='left',
                 bg=BG,height=4,wraplength=415).pack(fill='x',padx=18,pady=3)
        f=row()
        button(f,'Highlight',self.highlight)
        self.actbtn=button(f,'Review action',self.review,True)
        self.actbtn.config(state='disabled')
        button(f,'Stop',self.cancel)
        look.dress(w)
        w.after(80,self.poll)

    def wrap(self,fn):
        def run():
            try:fn()
            except Exception as exc:self.status.set(str(exc)[:200])
        return run

    def open(self,question=''):
        if self.job:
            self.w.lift()
            self.status.set('Finish or stop the current request first.')
            return
        look.reveal(self.w)
        self.refresh()
        self.query.delete(0,'end')
        self.query.insert(0,question)
        self.query.focus_set()

    def close(self):
        self.cancel()
        self.query.delete(0,'end')
        self.pick.set('')
        self.pick.config(values=[])
        self.targets=[]
        self.w.withdraw()

    def reset(self):
        self.epoch+=1
        if self.job:self.job.set()
        self.job=None
        self.marker.clear()
        self.snap=None
        self.list.delete(0,'end')
        self.actbtn.config(state='disabled',text='Review action')
        self.status.set('Scan reads accessible labels. Read visible text uses local OCR for guidance only.')

    def cancel(self):
        self.reset()
        self.status.set('Stopped. An action already sent cannot be recalled.')

    def refresh(self):
        self.reset()
        self.targets=g.choices()
        self.pick.set('')
        self.pick.config(values=[f"{i+1}   {r['title']}  ·  {r['pid']}" for i,r in enumerate(self.targets)])

    def target(self):
        i=self.pick.current()
        if i<0:raise RuntimeError('Choose a window first.')
        return self.targets[i]

    def window_action(self,verb):
        win=self.target()
        self.reset()
        h=g.window_action(win,verb)
        from plugins import memory
        memory.log('Window',verb,'Requested')
        self.status.set(verb+' requested.')
        epoch=self.epoch
        def check():
            if epoch!=self.epoch:return
            now=g.identity(h)
            if now['pid']!=win['pid']:raise RuntimeError('Target changed.')
            self.targets[self.pick.current()]=now
            ok={'Focus':api.GetForegroundWindow()==h,'Minimize':api.IsIconic(h),
                'Maximize':api.IsZoomed(h),'Restore':not(api.IsIconic(h) or api.IsZoomed(h))}[verb]
            self.status.set(verb+' confirmed.' if ok else 'Windows did not confirm the change.')
        self.w.after(350,self.wrap(check))

    def launch(self,message,fn,done):
        if self.job:raise RuntimeError('A request is running. Stop it first.')
        self.marker.clear()
        self.status.set(message)
        event=self.job=threading.Event()
        epoch=self.epoch
        def work():
            try:result=fn(event)
            except Exception as exc:result=exc
            self.results.put((epoch,done,result))
        threading.Thread(target=work,daemon=True).start()

    def poll(self):
        try:
            while not self.results.empty():
                epoch,done,result=self.results.get_nowait()
                if epoch!=self.epoch:continue
                self.job=None
                if isinstance(result,Exception):
                    self.status.set(str(result)[:210])
                    if self.snap and self.snap['spent']:self.actbtn.config(state='disabled')
                else:self.wrap(lambda:done(result))()
            if self.snap and not (self.snap['spent'] and self.job):
                try:
                    g.valid(self.snap['window'])
                    if self.snap['expires']<=time.monotonic():raise RuntimeError('Scan expired.')
                except RuntimeError as e:
                    self.reset()
                    self.status.set(str(e)+' Rescan to continue.')
            if (self.job or self.snap) and api.GetAsyncKeyState(27)&0x8000:self.cancel()
        finally:self.w.after(120,self.poll)

    def scan(self,ocr):
        win=self.target()
        if ocr and not messagebox.askokcancel('Local OCR','Read visible pixels inside the window rectangle? This includes overlapping content. Move private information out of view first.',parent=self.w):return
        self.reset()
        def read(stop):
            if ocr and stop.wait(.35):raise RuntimeError('Stopped.')
            return (g.ocr if ocr else g.scan)(win,stop)
        self.launch('Reading locally…',read,self.show)

    def show(self,snap):
        g.valid(snap['window'])
        self.snap=snap
        for i,r in enumerate(snap['items']):
            self.list.insert('end',f"{i+1:02}    {r['kind']}   /   {r['name'] or 'Unnamed field'}")
        n=len(snap['items'])
        self.status.set(f'{n} labels. Select one to point. No input sent.' if n else 'No controls exposed. Try Read visible text or Screen.')
        if n and self.query.get().strip():self.find()

    def ready(self):
        if self.job:raise RuntimeError('Wait for this request or press Stop.')
        if not self.snap or not self.snap['items']:raise RuntimeError('Scan a window first.')
        if self.snap['spent'] or self.snap['expires']<=time.monotonic():raise RuntimeError('Scan again before continuing.')
        g.valid(self.snap['window'])
        return self.snap

    def find(self):
        if self.snap is None:return self.scan(False)
        items=self.ready()['items']
        q=self.query.get().strip()
        if not q:raise RuntimeError('Enter a goal such as “Where can I start a new file?”')
        model=self.desk.c.model.get()[9:]
        self.list.selection_clear(0,'end')
        self.actbtn.config(state='disabled')
        def select(i):
            self.list.selection_clear(0,'end')
            self.list.selection_set(i)
            self.list.see(i)
            self.highlight()
        self.launch('Finding a label locally…',lambda _:g.locate(model,q,items),select)

    def explain(self):
        items=self.ready()['items']
        q=self.query.get().strip()
        model=self.desk.c.model.get()[9:]
        def show(answer):
            self.status.set(answer[:190])
            self.desk.note('Desktop guide  /  '+answer)
        self.launch('Asking local Ollama…',lambda _:g.explain(model,q,items),show)

    def selection(self):
        snap=self.ready()
        selected=self.list.curselection()
        if not selected:raise RuntimeError('Select a control first.')
        return snap,selected[0],snap['items'][selected[0]]

    def highlight(self):
        self.actbtn.config(state='disabled')
        self.marker.clear()
        snap,i,r=self.selection()
        self.marker.mark(snap['window'],r)
        op={'invoke':'button','fill':'empty field','guide':'guide only','select':'tab','toggle':'checkbox · '+r.get('state','')}[r['op']]
        self.status.set(f"#{i+1}   {r['name']}  ·  {op}. Check the highlighted position.")
        if r['op']!='guide':
            self.actbtn.config(state='normal',text={'invoke':'Review click','fill':'Review fill','select':'Review tab','toggle':'Review toggle'}[r['op']])

    def review(self):
        snap,i,r=self.selection()
        if r['op'] not in ('invoke','fill','select','toggle'):return
        text=''
        if r['op']=='fill':
            text=simpledialog.askstring('Prepare text','Insert one line into the empty field. No Enter.',parent=self.w)
            if not text:return
        if self.ready() is not snap:return
        self.marker.mark(snap['window'],r)
        title=snap['window']['title']
        action={'invoke':'Activate button','fill':'Insert this text','select':'Select tab',
                'toggle':'Toggle checkbox (currently '+r.get('state','')+')'}[r['op']]
        details=f"{action} once?\n\nWindow: {title[:160]}\nControl #{i+1}: {r['name'] or r['kind']}\nBounds: {r['box']}"
        if text:details+='\n\n'+text
        if not messagebox.askyesno('Confirm desktop input',details,default='no',parent=self.w):return
        if self.ready() is not snap:return
        self.actbtn.config(state='disabled')
        def done(result):
            self.reset()
            self.status.set(result)
            from plugins import memory
            memory.log('Guide',action+' '+r['name'],result)
            self.desk.note('Desktop guide  /  '+result)
        self.launch('Rechecking the target…',lambda stop:g.act(snap,i,text,stop),done)

