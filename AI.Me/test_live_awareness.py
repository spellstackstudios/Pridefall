"""Live checks of watching, alerts, circling and the working pill on a temporary window. Local model, no microphone."""
import sys,os,queue,time,tempfile,subprocess,threading,ctypes as ct
from pathlib import Path
from unittest.mock import Mock,patch
ct.windll.user32.SetProcessDpiAwarenessContext(ct.c_void_p(-4))
sys.path.insert(0,'AimeePhotoTest')
import tkinter as tk,flight
from plugins import memory,pilot,providers,guide as g,watcher
from PIL import ImageGrab
OUT=sys.argv[1] if len(sys.argv)>1 else None
pilot.TERMINALS.discard('powershell')
proc=subprocess.Popen(['powershell.exe','-NoProfile','-File','Phase5/fixture.ps1','540'],creationflags=subprocess.CREATE_NO_WINDOW)
root=tk.Tk();root.withdraw()
mic=Mock(root=root,mode='idle');mic.features.live=False;mic.audio.token=None
desk=Mock(mic=mic,web_stop=None,web_window=None);desk.website=lambda t:False
desk.c.model.get.return_value='Ollama / '+providers.VISION
def wait(fn,limit=15):
    end=time.monotonic()+limit
    while time.monotonic()<end:
        root.update();time.sleep(.015)
        if fn():return True
    return False
passed=[]
def check(name,ok,detail=''):
    passed.append(bool(ok));print('PASS' if ok else 'FAIL',name,detail,flush=True)
def press(name):
    from plugins import task_engine as e
    s=e.observe(g.identity(win['handle']),threading.Event());row=next(r for r in s['items'] if r['name']==name)
    g.bridge(dict(action=row['op'],target=row,task=True,text='',until=int((time.time()+8)*1000),**{k:s[k] for k in ('window','rootId','rootName','bounds')}),threading.Event())
try:
    providers.start()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td,patch('conversation.Conversation') as c:
        memory.DB=Path(td)/'x.db';c.return_value.events=events=queue.Queue()
        assert wait(lambda:any(w['pid']==proc.pid for w in g.choices()));win=next(w for w in g.choices() if w['pid']==proc.pid)
        f=flight.Flight(desk);wait(lambda:False,.6);pilot.bring_front(win['handle'])
        def shot(name):
            if OUT:
                w=f.w;x,y=w.winfo_rootx(),w.winfo_rooty();ImageGrab.grab(bbox=(x,y,x+w.winfo_width(),y+w.winfo_height()),all_screens=True).save(Path(OUT)/name)
        def say(*m):
            for v in m:events.put(v)
        check('sees the window in front',wait(lambda:'fixture' in f.watch.context(),8),repr(f.watch.context()[:80]))
        press('New')
        check('notices a change by itself',wait(lambda:'Created' in f.watch.context(),6),f.watch.context()[-90:])
        check('leaves field contents out','Keep this' not in f.watch.context())
        t=time.monotonic();say('~speech','=What just changed on this page?','~ready')
        wait(lambda:f.chat_job and not f.job,20);check('explains what changed','created' in f.caption.get().casefold(),f'{time.monotonic()-t:.1f}s '+f.caption.get()[:120])
        pilot.bring_front(win['handle']);say('~speech','=Tell me when the Example checkbox is ticked.','~ready')
        wait(lambda:f.alerts,5);early=wait(lambda:not f.alerts,7);check('waits while it is not true',not early)
        press('Example');t=time.monotonic();check('speaks up when it is',wait(lambda:not f.alerts,14) and 'Heads up' in f.caption.get(),f'{time.monotonic()-t:.1f}s '+f.caption.get())
        pilot.bring_front(win['handle']);say('~speech','=Circle the Example checkbox.','~ready')
        check('circles it',wait(lambda:f.marker.layer is not None and not f.pilot,8),f.caption.get());f.marker.clear()
        f.last_action=('',-100)
        # A sentence arriving in pieces, as the recognizer delivers it.
        press('Example');pilot.bring_front(win['handle'])
        with patch.object(pilot.Pilot,'open_app',lambda self,n:(self.rest(.1),'opened '+n)[1]):
            say('~speech','~partial Open Paint, then');wait(lambda:False,.2);say('~partial Open Paint, then check');wait(lambda:False,.2);say('~partial Open Paint, then check Example')
            check('starts before the sentence ends',wait(lambda:f.pilot is not None,3));wait(lambda:False,.25);shot('pill.png')
            say('=Open Paint, then check Example.','~ready');check('finishes the rest',wait(lambda:not f.pilot,10) and 'All 2' in f.caption.get(),f.caption.get())
        item=next(r for r in pilot.look(g.identity(win['handle'])) if r['name']=='Example');check('checkbox is on',item['state']=='On')
        cpu=time.process_time();t=time.monotonic();wait(lambda:False,4);print(f'idle watching uses {100*(time.process_time()-cpu)/(time.monotonic()-t):.1f}% of one core')
        shot('full.png');f.close()
finally:
    proc.terminate();root.destroy()
print(sum(passed),'of',len(passed),'passed')
