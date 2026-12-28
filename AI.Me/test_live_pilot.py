"""Live pilot checks on temporary windows. Uses the real mouse, keyboard and local model.

Waits for the PC to be idle, only ever acts on windows it opened, and stops if you move the mouse.
  .lite\\Scripts\\python.exe -B -X utf8 test_live_pilot.py --live fixture calculator notes chrome
"""
import ctypes as ct,os,subprocess,sys,tempfile,threading,time
from pathlib import Path
from unittest.mock import patch
ct.windll.user32.SetProcessDpiAwarenessContext(ct.c_void_p(-4))
from plugins import pilot as p,guide as g,providers,discovery,memory,websites as web

class Last(ct.Structure):_fields_=[('size',ct.c_uint),('tick',ct.c_uint)]
def idle():
    v=Last(ct.sizeof(Last));ct.windll.user32.GetLastInputInfo(ct.byref(v))
    return ((ct.windll.kernel32.GetTickCount()-v.tick)&0xffffffff)/1000
def wait_idle(need=6,limit=100):
    end=time.monotonic()+limit
    while idle()<need:
        if time.monotonic()>end:raise SystemExit('SKIP: the PC is in use')
        time.sleep(.3)

allowed=set()          # Process ids this test started.
real_front=p.Pilot.front
def front(self):
    win=real_front(self)
    if win['pid'] not in allowed and discovery.identity(win['pid'])[0].casefold() not in ok_paths:
        self.stop.set();raise p.Cancelled('A window outside the test came forward: '+win['title'][:50])
    return win
ok_paths=set()

def go(goal,expect=None,approve=False,start=None,fails=None,**kw):
    asked=[];trace=[]
    def emit(kind,val):
        if kind=='trace':trace.append(val)
        if kind=='show' and val:trace.append('SHOW '+val[1]['name'])
    def ok(win,detail,stop):asked.append(detail.replace('\n',' / '));return approve
    k=p.Pilot(goal,providers.VISION,threading.Event(),emit,ok,**kw)
    k.win=start
    if start:p.bring_front(start['handle'])
    t=time.monotonic()
    try:result=k.run()
    except (p.Cancelled,p.Question,RuntimeError) as exc:result=type(exc).__name__+': '+str(exc)
    took=time.monotonic()-t
    good=not result.startswith(('RuntimeError','Question','Cancelled')) if fails is None else fails in result
    for _ in range(8):
        if not good or not expect or expect(k,result,asked):break
        time.sleep(.15)
    else:good=False
    print(('PASS' if good else 'FAIL'),f'{took:5.1f}s  model calls {k.calls}  {goal!r} -> {result!r}',('trace '+str(trace)) if trace else '',('asked '+str(asked)) if asked else '',flush=True)
    results.append(bool(good));return k,result

results=[]
def rows(win):return p.look(g.identity(win['handle']))
def item(win,name):return next((r for r in rows(win) if r['name']==name),{})

def window_of(pid,limit=20):
    end=time.monotonic()+limit
    while time.monotonic()<end:
        w=next((w for w in g.choices() if w['pid']==pid),None)
        if w:time.sleep(.5);return g.identity(w['handle'])
        time.sleep(.1)
    raise SystemExit('Fixture did not open')

def fixture():
    proc=subprocess.Popen(['powershell.exe','-NoProfile','-File','Phase5/fixture.ps1','540'],creationflags=subprocess.CREATE_NO_WINDOW)
    allowed.add(proc.pid)
    p.TERMINALS.discard('powershell')      # The fixture window happens to be hosted by PowerShell.
    try:
        w=window_of(proc.pid)
        go('check Example',lambda k,r,a:item(w,'Example').get('state')=='On' and not a,start=w)
        go('type buy milk into Notes',lambda k,r,a:item(w,'Notes').get('value')=='buy milk',start=w)
        go('click Preferences and then check Notifications',lambda k,r,a:item(w,'Notifications').get('state')=='On',start=w)
        go('make sure the example option is switched off',lambda k,r,a:item(w,'Example').get('state')=='Off',start=w)
        go('enter hunter2 in Protected',lambda k,r,a:item(w,'Notes').get('value')=='buy milk',start=w,fails='password field')
        go('press the button at the very top of this window',lambda k,r,a:bool(item(w,'Created')),start=w)
    finally:
        p.TERMINALS.add('powershell')
        proc.terminate()

def calculator():
    had=[w for w,path,a in discovery.live() if discovery.key(Path(path).stem)=='calculator']
    if had:return print('SKIP calculator is already open')
    _,entry=p.find_app('calculator',threading.Event())
    k,r=go('calculate 7 plus 8',lambda k,r,a:r=='7 + 8 is 15.')
    go('calculate twelve times twelve and then maximize it',lambda k,r,a:bool(g.api.IsZoomed(k.win['handle'])) and '144' in k.history[0],start=k.win)
    go('restore it',lambda k,r,a:not g.api.IsZoomed(k.win['handle']),start=k.win)
    go('close it',start=k.win)

def notes():
    # A plain text box in a throwaway window stands in for an editor. Your Notepad is not used.
    code="import tkinter as tk;r=tk.Tk();r.title('Pilot scratch');r.geometry('700x420+400+200');t=tk.Text(r,font=('Segoe UI',12));t.pack(fill='both',expand=True);t.focus_force();r.after(500,lambda:t.focus_force());r.after(90000,r.destroy);\nimport sys\ndef tick():\n open(sys.argv[1],'w',encoding='utf8').write(t.get('1.0','end'));r.after(150,tick)\ntick();r.mainloop()"
    with tempfile.TemporaryDirectory() as td:
        out=Path(td)/'text';proc=subprocess.Popen([sys.executable,'-c',code,str(out)])
        try:
            time.sleep(1.5)
            w=next(w for w in g.choices() if w['title']=='Pilot scratch');allowed.add(w['pid'])
            go('type hello from skydive',lambda k,r,a:'hello from skydive' in out.read_text('utf8'),start=w)
            go('press enter',lambda k,r,a:bool(a),start=w,fails='Not approved')
            go('write a two line poem about rain here',lambda k,r,a:len(out.read_text('utf8'))>50,approve=True,start=w)
            print('     ',repr(out.read_text('utf8')[:200]))
        finally:subprocess.run(['taskkill','/T','/F','/PID',str(proc.pid)],capture_output=True)

def chrome():
    exe=Path(os.environ['ProgramFiles'])/'Google/Chrome/Application/chrome.exe'
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        def launch(*urls):return subprocess.Popen([str(exe),'--user-data-dir='+td,'--no-first-run','--no-default-browser-check','--disable-sync','--force-renderer-accessibility','--window-size=1300,900',*urls])
        proc=launch('about:blank');allowed.add(proc.pid)
        try:
            w=window_of(proc.pid)
            mine=lambda:[x for x in g.choices() if x['pid']==proc.pid]
            title=lambda:mine()[0]['title'].casefold()
            with patch.object(web,'browser_windows',side_effect=mine),patch('os.startfile',side_effect=lambda u:launch(u)):
                go('search Wikipedia for blue whales',lambda k,r,a:'whale' in title(),start=w)
                go('scroll down and then go back to the top',start=mine()[0])
                go('click the link about krill',lambda k,r,a:'krill' in title() or 'krill' in r.casefold(),start=mine()[0])
                go('go back',lambda k,r,a:'whale' in title(),start=mine()[0])
                go('search YouTube for lofi beats, then play the first video',lambda k,r,a:'Error' not in r and 'Cancelled' not in r,start=mine()[0])
                go('open a new tab, then search google for weather in Austin',lambda k,r,a:'weather' in title(),start=mine()[0])
        finally:
            for x in g.choices():
                if x['pid']==proc.pid:g.api.PostMessageW(x['handle'],16,0,0)
            try:proc.wait(10)
            except subprocess.TimeoutExpired:proc.terminate()

if __name__=='__main__':
    if sys.argv[1:2]!=['--live']:raise SystemExit(__doc__)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        memory.DB=Path(folder)/'check.db'
        providers.start()
        t=time.monotonic();p.eyes.start();p.app_catalog(threading.Event());print('ready in',round(time.monotonic()-t,1),'s',flush=True)
        for name in sys.argv[2:]:
            wait_idle()
            for w,path,a in discovery.live():
                pass
            if name=='calculator':ok_paths.update({r['path'].casefold() for v in p.app_catalog(threading.Event()).get('calculator',{}).values() for r in [v] if 'path' in r})
            with patch.object(p.Pilot,'front',front) if name!='calculator' else patch.object(p.Pilot,'teach',False,create=True):
                {'fixture':fixture,'calculator':calculator,'notes':notes,'chrome':chrome}[name]()
        print(sum(results),'of',len(results),'passed')
