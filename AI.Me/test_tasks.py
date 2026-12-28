import sys,time,tkinter as tk,tempfile,threading
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,'AimeePhotoTest')
import client as m,desk,mic_control,face_overlay
from plugins import providers,task_plan as plan,task_engine as e,guide as g
import subprocess
procs=[]
def fixture(x):
    p=subprocess.Popen(['powershell.exe','-NoProfile','-File','Phase3/fixture.ps1',str(x)],creationflags=subprocess.CREATE_NO_WINDOW)
    procs.append(p)
    for _ in range(90):
        target=next((r for r in g.choices() if r['pid']==p.pid and r['title']==f'Pridefall fixture {p.pid}'),None)
        if target:
            time.sleep(.5)
            return g.identity(target['handle'])
        time.sleep(.1)
    raise RuntimeError('Fixture unavailable')


root=tk.Tk()
root.withdraw()
errors=[]
root.report_callback_exception=lambda *a:errors.append(a)
def wait(cond,timeout=90):
    end=time.monotonic()+timeout
    while not cond() and time.monotonic()<end and not errors:
        root.update()
        time.sleep(.025)
    assert not errors,errors
    assert cond(),t.progress.get()
try:
    win=fixture(24)
    mic=mic_control.Mic(root,m.ReplyAudio())
    with patch.object(providers,'start',return_value=[providers.VISION]),patch('tkinter.Toplevel.deiconify',lambda *a:None):
        show,hide=face_overlay.overlay(root,root.destroy,tk.StringVar(value='Mute'),lambda:None,on_exit=root.destroy,mic=mic)
        mic.show=show
        mic.reply=lambda a:None
        d=mic.features.desk=desk.Desk(mic)
        d.entry.insert(0,'New task fill Notes with Pridefall and check Example then select Second')
        d.submit()
        t=d.tasks
        assert t
        t.boxes['A'].current(1+t.targets.index(win))
        t.generate(True)
        wait(lambda:t.job is None)
        print(t.progress.get(),t.editor.get('1.0','end'),flush=True)
        assert t.script()=='A fill Notes = Pridefall\nA check Example\nA select Second'
        with tempfile.TemporaryDirectory() as folder,patch.object(plan,'STORE',Path(folder)/'routines.json'):
            plan.save('Test',t.script())
            t.replace('')
            t.names.set('Test')
            t.load()
            assert 'Pridefall' in t.script()
        with patch.object(t,'review',return_value=False):t.run()
        assert not t.job
        with patch.object(t,'review',return_value=True):t.run()
        wait(lambda:t.job is None)
        print(t.progress.get(),flush=True)
        assert t.progress.get().startswith('Completed 3')
        rows=e.observe(win,threading.Event())['items']
        assert next(r for r in rows if r['name']=='Example')['state']=='On'
        assert next(r for r in rows if r['name']=='Notes')['op']=='guide'
        t.replace('A pause\nA wait New')
        with patch.object(t,'review',return_value=True):t.run()
        wait(lambda:t.pausebutton['text']=='Resume')
        t.pause()
        wait(lambda:t.job is None)
        assert t.progress.get().startswith('Completed 2')
        assert mic.guide_phrase('Automate my workspace')
        assert t.goal.get()=='my workspace'
        d.clear()
        assert not t.editor.get('1.0','end').strip()
        print('PASS real Ollama / Tk / run / load / pause / voice routing / clear')
finally:
    root.destroy()
    for p in procs:
        if p.poll() is None:p.terminate()
        p.wait()
