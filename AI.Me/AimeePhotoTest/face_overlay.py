"""Voice Link wake overlay. All widget updates run on Tk's event thread."""
import math
import time
import tkinter as tk

import look
from look import CARD, MINT, FG, SEL, DANGER, ONDANGER, font

def overlay(root, cancel, mute_label=None, toggle=None, speaking=lambda:False, portrait_on=True, on_exit=None, mic=None):
    pop = tk.Toplevel(root)
    pop.withdraw()
    pop.overrideredirect(True)
    pop.attributes("-topmost", True)
    pop.configure(bg="#ff00ff")
    pop.attributes("-transparentcolor", "#ff00ff")
    pop.geometry(f"+{max(0,root.winfo_screenwidth()-320)}+24")
    portrait = tk.Canvas(pop,bg="#ff00ff",width=300,height=214,highlightthickness=0)
    if portrait_on: portrait.pack()
    from pathlib import Path
    from PIL import Image, ImageDraw, ImageFont, ImageTk
    import json
    config = Path(__file__).with_name("popup-position.json")
    home = (max(0,root.winfo_screenwidth()-320),24)
    try:
        x,y=json.loads(config.read_text())
        if type(x)!=int or type(y)!=int: raise ValueError()
        position=(x,y)
    except (ValueError,TypeError,OSError):
        position=home
    drag=None

    size_file=config.with_name("popup-size.txt")
    def limit(n):
        return max(126,min(n,480,int(root.winfo_screenheight()*.52)))
    try: side=limit(int(size_file.read_text()))
    except (ValueError,OSError): side=214
    def width_for(n): return max(290,n+86)
    panel_width=width_for(side)
    portrait.configure(width=panel_width,height=side)
    def move(x,y):
        height=pop.winfo_reqheight()
        x=max(0,min(x,pop.winfo_screenwidth()-panel_width))
        y=max(0,min(y,pop.winfo_screenheight()-height))
        pop.geometry(f"+{x}+{y}")

    def begin(e):
        nonlocal drag
        drag=(e.x_root-pop.winfo_x(),e.y_root-pop.winfo_y())

    def slide(e):
        if drag:
            move(e.x_root-drag[0],e.y_root-drag[1])

    def release(e):
        nonlocal drag,position
        if not drag: return
        slide(e)
        drag=None
        pop.update_idletasks()
        position=(pop.winfo_x(),pop.winfo_y())
        try:
            config.write_text(json.dumps(position))
        except OSError:
            pass

    def grip(widget):
        widget.configure(cursor="fleur")
        widget.bind("<ButtonPress-1>",begin)
        widget.bind("<B1-Motion>",slide)
        widget.bind("<ButtonRelease-1>",release)
    grip(portrait)

    class Caption(tk.Label):
        def __init__(self,heading=False):
            super().__init__(pop,bg="#ff00ff",bd=0,highlightthickness=0,padx=0,pady=0)
            self.heading=heading
            self.pack()
            grip(self)
            self.write("")
        def write(self,text):
            self.text=text
            font_size=14 if self.heading else max(12,min(25,round(15*side/214)))
            font_size=max(11,round(font_size*look.scale()))
            self.font=ImageFont.truetype(look.font_file(look.now["font"]),font_size)
            spacing=font_size+7 if not self.heading else 22
            width=170 if self.heading else panel_width-16
            lines=[]
            line=""
            for word in text.split():
                if self.font.getlength((line+" "+word).strip())>width and line:
                    lines.append(line)
                    line=""
                while self.font.getlength(word)>width:
                    cut=1
                    while cut<len(word) and self.font.getlength(word[:cut+1])<=width:
                        cut+=1
                    lines.append(word[:cut])
                    word=word[cut:]
                line=(line+" "+word).strip()
            lines.append(line)
            im=Image.new("RGBA",(panel_width,spacing*len(lines)+10))
            draw=ImageDraw.Draw(im)
            for row,line in enumerate(lines):
                draw.text((((panel_width-150)//2 if self.heading and mic else panel_width//2),spacing//2+5+spacing*row),line,font=self.font,anchor="mm",
                          fill="#8de9ef" if self.heading and look.now["theme"]=="Midnight mint" else look.THEMES[look.now["theme"]]["CARD" if look.light() else "MINT"] if self.heading else "white",stroke_width=2,stroke_fill="#041319")
            im.putalpha(im.getchannel("A").point(lambda a:255 if a>110 else 0))
            self.photo=ImageTk.PhotoImage(im)
            self.configure(image=self.photo)
            def fit():
                if drag is None: move(*position)
            pop.after_idle(fit)
    status=Caption(True)
    caption=Caption()
    visible = False
    timer = None

    menu_open=False

    def menu_active():
        if menu_open:return True
        if not on_exit:return False
        # Native Windows menus can stay in their own loop after Tk posts them.
        import ctypes as ct
        class GuiInfo(ct.Structure):
            _fields_=[("size",ct.c_uint),("flags",ct.c_uint),
                      ("windows",ct.c_void_p*6),("caret",ct.c_int*4)]
        info=GuiInfo(ct.sizeof(GuiInfo))
        thread=ct.windll.kernel32.GetCurrentThreadId()
        return bool(ct.windll.user32.GetGUIThreadInfo(thread,ct.byref(info)) and info.flags & 0x14)

    def reveal():
        if not menu_active():
            pop.deiconify()
            pop.lift()

    def hide():
        nonlocal visible, timer
        if timer:
            root.after_cancel(timer)
        timer = None
        visible = False
        if not menu_active():pop.withdraw()

    button = None
    if toggle:
        button = look.Button(pop,textvariable=mute_label,command=toggle,bg=CARD,fg=FG,font=font(9,1,fixed=1),padx=7,pady=3)
        button.place(in_=status,relx=1.0,rely=.5,x=-20,anchor="e")
    handle=tk.Canvas(pop,width=16,height=17,bg=CARD,highlightthickness=0,cursor="size_nw_se")
    for offset in (3,7,11):
        handle.create_line(offset,14,14,offset,fill=look.color(MINT),width=1,tags="grip")
    handle.place(in_=status,relx=1,x=-1,rely=.5,anchor="e")
    origin=None
    def resize_start(e):
        nonlocal origin
        origin=(e.x_root,e.y_root,side)
    def resize(e):
        nonlocal side,panel_width
        if origin is None: return
        dx,dy=e.x_root-origin[0],e.y_root-origin[1]
        value=limit(origin[2]+(dy if abs(dy)>=abs(dx) else dx))
        if value==side: return
        side=value
        panel_width=width_for(side)
        portrait.configure(width=panel_width,height=side)
        status.write(status.text)
        caption.write(caption.text)
    def resize_end(e):
        nonlocal origin
        resize(e)
        origin=None
        try: size_file.write_text(str(side))
        except OSError: pass
    handle.bind("<ButtonPress-1>",resize_start)
    handle.bind("<B1-Motion>",resize)
    handle.bind("<ButtonRelease-1>",resize_end)
    if on_exit:
        for option,value in dict(background=CARD,foreground=FG,activeBackground=SEL,activeForeground=FG,selectColor=MINT,borderWidth=0).items():
            pop.option_add("*Menu."+option,value)
        pop.option_add("*Menu.font",font(10))
        menu=tk.Menu(pop,tearoff=False)
        if mic:
            mic.attach(pop,status,caption,menu)
        import motion
        faces=tk.Menu(menu,tearoff=False)
        menu.add_cascade(label="Face",menu=faces)
        portrait.face=tk.StringVar(value=motion.preference())
        mic.features.face=portrait.face
        for key,title in [("orb","Maistro green sphere"),("portrait","AI.Me digital portrait")]:
            faces.add_radiobutton(label=title,variable=portrait.face,value=key,
                                  command=lambda:motion.select(portrait.face.get()))
        from plugins import humanoit
        faces.add_separator()
        faces.add_command(label="Check Humanoit GLB…",command=lambda:humanoit.preview(pop))
        menu.add_command(label="Exit AI.Me",command=on_exit)
        def context_menu(event):
            nonlocal menu_open
            if menu_open:return "break"
            menu_open=True
            try:
                menu.tk_popup(event.x_root,event.y_root)
            finally:
                menu_open=False
                if pop.winfo_exists() and not visible:pop.withdraw()
            return "break"
        pop.bind("<Button-3>",context_menu)
    def finish():
        nonlocal timer
        if speaking() or drag is not None:
            timer = root.after(400,finish)
        elif on_exit:
            timer = None
            caption.write("")
        else:
            hide()

    close = look.Button(pop,text="×",command=on_exit or hide,bg=CARD,fg=FG,font=font(10,1,fixed=1),padx=8,pady=2)
    close.place(in_=status,relx=0,rely=.5,x=5,anchor="w")
    if mic and portrait_on:
        controls=[close,handle,button,mic.btn,mic.screen]
        layout={widget:widget.place_info() for widget in controls}
        def hover():
            x,y=pop.winfo_pointerxy()
            inside=(pop.winfo_x()<=x<pop.winfo_x()+pop.winfo_width() and
                    pop.winfo_y()<=y<pop.winfo_y()+pop.winfo_height())
            for widget in controls:
                reveal=inside or mic.mode!="idle" or origin is not None or drag is not None
                if widget is mic.screen and mic.mode!="idle": reveal=False
                if reveal and not widget.place_info(): widget.place(**layout[widget])
                elif not reveal and widget.place_info(): widget.place_forget()
            root.after(75,hover)
        root.after(100,hover)
    if mic and hasattr(mic,"features"):
        badge=look.Button(pop,text="● LIVE",bg=DANGER,fg=ONDANGER,font=font(8,1,fixed=1),padx=7,pady=3)
        def stop_view():
            mic.features.watch.set(False)
            mic.features.toggle_view()
        badge.configure(command=stop_view)
        def check_view():
            if mic.features.view.active:
                badge.place(x=4,y=4) if portrait_on else badge.place(in_=status,x=32,rely=.5,anchor="w")
            else: badge.place_forget()
            root.after(200,check_view)
        check_view()
    def keep_above():
        if visible and drag is None and not menu_active():
            pop.attributes("-topmost",True)
            pop.lift()
        root.after(1200,keep_above)
    keep_above()
    def restyle():
        if not pop.winfo_exists():return
        look.paint(pop)
        handle.itemconfigure("grip",fill=look.color(MINT))
        status.write(status.text)
        caption.write(caption.text)
    look.listeners[:]=[restyle]
    restyle()
    last = ("", 0)
    def update(kind, value):
        nonlocal last
        nonlocal visible, timer
        if kind=="mic":
            if timer: root.after_cancel(timer)
            timer=None
            visible=True
            status.write("")
            caption.write(value)
            reveal()
            return
        if kind=="reply":
            now = time.monotonic()
            if last[0] == value and now-last[1] < 4:
                return
            last = (value, now)
            hide()
            visible = True
            import textwrap
            pages = textwrap.wrap(" ".join(value.split()), width=290) or ["Done"]
            def show(index):
                nonlocal timer
                suffix = f"   {index+1}/{len(pages)}" if len(pages)>1 else ""
                status.write((suffix.strip() or "AI.Me") if mic else "MAISTRO"+suffix)
                caption.write(pages[index])
                delay = max(6500, len(pages[index])*55)
                timer = root.after(delay, finish if index+1==len(pages) else lambda:show(index+1))
            show(0)
            reveal()
            return
        if kind=="popup":
            hide()
            visible=True
            status.write("MAISTRO  /  Listening…")
            caption.write("Speak now")
            reveal()
        elif not visible or timer:
            return
        elif kind=="state" and not value.startswith("Waiting for Hey"):
            status.write(value)
        elif kind in ("draft","partial","error","unsent"):
            text=" ".join(value.split())

            if kind=="unsent":
                status.write("Not sent")
            caption.write(("…"+text[-297:]) if len(text)>300 else text or "No speech detected")
        elif kind=="done":
            timer=root.after(2400,hide)

    import motion
    if portrait_on: motion.animate(root,portrait,speaking)
    return update, hide


def session_files(thread):
    import os,re
    from pathlib import Path
    home=Path(os.environ.get("CODEX_HOME",Path.home()/".codex"))
    pattern=re.compile(r"^rollout-\d{4}-\d\d-\d\dT\d\d-\d\d-\d\d-"+re.escape(thread)+r"(?:_[a-f0-9-]{36})?\.jsonl$")
    return sorted(p for p in (home/"sessions").rglob("*"+thread+"*.jsonl") if pattern.match(p.name))

def final_text(line):
    import json
    if b"task_complete" not in line: return
    try: event=json.loads(line)
    except ValueError: return
    body=event.get("payload") or {}
    if event.get("type")=="event_msg" and body.get("type")=="task_complete":
        return body.get("last_agent_message")

def last_reply(thread):
    for path in reversed(session_files(thread)):
        last=None
        with path.open("rb") as stream:
            for line in stream:
                last=final_text(line) or last
        if last: return last
    return "No completed reply found for this chat."

def watch_chat(root,thread,deliver):
    import threading,queue
    found=queue.Queue()
    paths=session_files(thread)
    offsets={p:p.stat().st_size for p in paths}
    def refresh():
        try: found.put(session_files(thread))
        except OSError: pass
    def scan():
        threading.Thread(target=refresh,daemon=True).start()
        root.after(12000,scan)
    def poll():
        while not found.empty():
            for p in found.get_nowait(): offsets.setdefault(p,0)
        for path in list(offsets):
            try:
                with path.open("rb") as stream:
                    stream.seek(offsets[path])
                    for line in stream:
                        if not line.endswith(b"\n"): break
                        offsets[path]=stream.tell()
                        text=final_text(line)
                        if text: deliver(text)
            except OSError: pass
        root.after(600,poll)
    root.after(600,poll)
    root.after(12000,scan)
    return bool(paths)


