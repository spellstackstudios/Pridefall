"""The shared look: settings, live theme changes, rounded widgets, voice changes. --live also measures glass and text contrast."""
import sys,tempfile,time,tkinter as tk,ctypes as ct
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch
ct.windll.user32.SetProcessDpiAwarenessContext(ct.c_void_p(-4))
sys.path.insert(0,'AimeePhotoTest')
import look,flight
from plugins import memory

def shine(c):
    v=[(x/255/12.92 if x/255<=.03928 else ((x/255+.055)/1.055)**2.4) for x in c]
    return .2126*v[0]+.7152*v[1]+.0722*v[2]
def contrast(a,b):
    a,b=sorted((shine(a),shine(b)));return (b+.05)/(a+.05)

# Every theme is readable without glass.
for name,t in look.THEMES.items():
    for ink,back,least in [('FG','BG',7),('FG','CARD',7),('SUB','BG',4.5),('SUB','CARD',4.5),('MINT','BG',4.5),('ON','MINT',4.5),('FG','SEL',4.5),('WARNTEXT','WARN',4.5),('ONDANGER','DANGER',4.5)]:
        assert contrast(look.rgb(t[ink]),look.rgb(t[back]))>=least,(name,ink,back,round(contrast(look.rgb(t[ink]),look.rgb(t[back])),2))

# Requests by voice.
L=flight.look_change
root=tk.Tk();root.withdraw()
assert L('use the lavender theme')==dict(theme='Lavender dusk') and L('change the theme to ocean blue')==dict(theme='Ocean blue') and L('switch to the vanilla theme')==dict(theme='Vanilla latte')
assert L('turn off animations')==dict(motion=0) and L('animations on')==dict(motion=1) and L('turn the glass off')==dict(glass='Off')
assert L('make it more see-through')['clarity']==look.now['clarity']+20 and L('less transparent')==dict(clarity=look.now['clarity']-20)
assert L('change the font to georgia')==dict(font='Georgia')
for other in ('change the theme','open the theme park website','play my theme song','what font is this','glass animals','turn off the music','use the big theme'):assert not L(other),other

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td,patch.object(memory,'DB',Path(td)/'x.db'):
    look.load();assert look.now['theme']=='Midnight mint' and look.now['glass']=='Frosted'
    look.change(motion=0,glass='Off')
    # Broken or hostile values fall back.
    memory.configure(look_theme='nope',look_clarity='abc',look_corners='999',look_glass='x');look.load()
    assert (look.now['theme'],look.now['clarity'],look.now['corners'],look.now['glass'])==('Midnight mint',35,24,'Frosted')
    look.change(**dict(look.DEFAULTS,motion=0,glass='Off'))
    w=tk.Toplevel(root,bg=look.BG);w.geometry('520x420+80+80')
    hits=[];var=tk.StringVar(value='a');on=tk.BooleanVar()
    label=tk.Label(w,text='x',bg=look.BG,fg=look.SUB);label.pack()
    b=look.Button(w,text='Go',bg=look.MINT,fg=look.ON,command=lambda:hits.append(1),padx=9);b.pack()
    c=look.Choice(w,var,'b',text='B');c.pack()
    s=look.Switch(w,'Switch',on,lambda:hits.append(2));s.pack()
    r=look.Slider(w,-10,10,command=lambda v:hits.append(v));r.pack(fill='x')
    e=look.Entry(w,bg=look.CARD,fg=look.FG);e.pack(fill='x');e.insert(0,'words')
    t=look.Text(w,scroll=True,bg=look.CARD,fg=look.FG,height=3);t.pack(fill='both');t.tag_config('who',foreground=look.MINT)
    m=look.Message(w,text='long words '*20,bg=look.CARD,fg=look.FG);m.pack(fill='x')
    ttk.Combobox(w,values=['1']).pack()
    look.dress(w);root.update()
    assert int(str(m['width']))>400,'Messages wrap to their card'
    b.invoke();assert hits==[1]
    b.config(state='disabled');b.invoke();assert hits==[1] and b['state']=='disabled'
    b.config(state='normal',text='A longer label');root.update();assert b['text']=='A longer label' and b.winfo_reqwidth()>80
    c.invoke();assert var.get()=='b'
    s.invoke();assert on.get() and hits[-1]==2 and s.at==1
    r.set(3);r.nudge(1);assert r.get()==4 and hits[-1]==4;r.set(99);assert r.get()==10
    b.event_generate('<ButtonPress-1>',x=5,y=5);b.event_generate('<ButtonRelease-1>',x=5,y=5);root.update();assert hits[-1]==1
    b.event_generate('<ButtonPress-1>',x=5,y=5);b.event_generate('<ButtonRelease-1>',x=-50,y=5);root.update();assert hits.count(1)==2,'Sliding off cancels'
    # Theme, font and size reach open widgets, there and back.
    for theme in [*look.THEMES,'Midnight mint']:
        look.change(theme=theme);root.update();p=look.THEMES[theme]
        assert (str(w['bg']),str(label['fg']),str(e['bg']),str(t.tag_cget('who','foreground')))==(p['BG'],p['SUB'],p['CARD'],p['MINT']),theme
    label.config(fg='#123456');look.change(theme='Ocean blue');assert str(label['fg'])=='#123456','Own colours are left alone'
    f=look.font(10);small=f.metrics('linespace');look.change(size='Extra large',font='Georgia');assert f.actual('family')=='Georgia' and f.metrics('linespace')>small
    look.now['font']='';look.load();assert (look.now['theme'],look.now['font'],look.now['size'])==('Ocean blue','Georgia','Extra large'),'Saved'
    for corners in (0,24):look.change(corners=corners);root.update()
    for family in look.installed():assert look.ImageFont.truetype(look.font_file(family),14)
    # Motion always finishes, also when it is replaced or the window closes in the middle.
    look.change(motion=1);seen=[]
    def spin(sec):
        end=time.monotonic()+sec
        while time.monotonic()<end:root.update();time.sleep(.005)
    look.tween(w,500,lambda v:seen.append(('old',v)));look.tween(w,60,lambda v:seen.append(('new',v)),lambda:seen.append('done'));spin(.2)
    assert seen[-2:]==[('new',1),'done'] and [x[0] for x in seen].count('old')==1
    w.withdraw();look.reveal(w);spin(.4);assert w.winfo_ismapped() and float(w.attributes('-alpha'))==look.opacity()
    look.reveal(w);look.tween(b,200,lambda v:b.draw());w.destroy();spin(.3)
    look.change(theme='Midnight mint');look.refresh()

    if '--live' in sys.argv:
        from PIL import ImageGrab
        backs=[]
        for i,shade in enumerate(('white','black')):
            q=tk.Toplevel(root,bg=shade);q.overrideredirect(True);q.geometry(f'500x420+{60+500*i}+60');q.attributes('-topmost',True);backs.append(q)
        w=tk.Toplevel(root,bg=look.BG);w.geometry('800x300+160+110');w.attributes('-topmost',True)
        rows={}
        for name in ('FG','SUB'):rows[name]=tk.Frame(w,bg=look.TOKENS[name],height=30);rows[name].pack(fill='x')
        rows['CARD']=tk.Frame(w,bg=look.CARD,height=60);rows['CARD'].pack(fill='x')
        look.dress(w);spin(.3);w.lift();w.focus_force();spin(.3)
        def read():
            x,y=w.winfo_rootx(),w.winfo_rooty();im=ImageGrab.grab(bbox=(x,y,x+800,y+300)).convert('RGB')
            at=lambda y:(im.getpixel((60,y)),im.getpixel((740,y)))
            return dict({k:at(v.winfo_y()+v.winfo_height()//2) for k,v in rows.items()},BG=at(260))
        for theme in look.THEMES:
            through=[]
            for clarity in (0,30,100):
                look.change(save=False,theme=theme,clarity=clarity,glass='Frosted',motion=0);spin(.25);v=read()
                worst=min(contrast(v[a][i],v[b][i]) for a in ('FG','SUB') for b in ('CARD','BG') for i in (0,1))
                through.append(sum(v['BG'][0])/3-sum(v['BG'][1])/3)
                print(f"{theme:15} see-through {clarity:3}%  backdrop shows {through[-1]:4.0f}  worst text contrast {worst:.1f}",flush=True)
                assert worst>=(4.5 if clarity<=30 else 3),'Text must stay readable'
            assert through[0]+15<through[1]<through[2]-5,through
        print('PASS live glass')
root.destroy()
print('PASS look settings, themes, fonts, widgets, motion and voice changes')
