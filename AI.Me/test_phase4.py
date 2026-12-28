"""Integration test. All inputs are restricted to our disposable WPF process."""
import sys, time, threading, subprocess
from types import SimpleNamespace
from unittest.mock import patch
import tkinter as tk
from PIL import Image
from plugins import awareness as live, guide as g, providers, task_engine as engine

sys.path.insert(0,'AimeePhotoTest')
from tasks import Tasks

gate=live.FrameGate()
frame=Image.new('L',(256,160),100)
assert gate.feed(frame)==(0,0,256,160)
frame.putpixel((66,33),106)
assert gate.feed(frame) is None
frame.putpixel((66,33),107)
assert gate.feed(frame)==(66,33,67,34)
assert gate.feed(frame) is None

root=tk.Tk()
root.withdraw()
errors=[]
root.report_callback_exception=lambda *args:errors.append(args)
model=providers.VISION
providers.start()
ui=Tasks(SimpleNamespace(w=root,c=SimpleNamespace(model=tk.StringVar(value='Ollama / '+model))))
def wait(cond,limit=50):
    end=time.monotonic()+limit
    while not cond() and time.monotonic()<end and not errors:
        root.update()
        time.sleep(.02)
    assert not errors,errors
    assert cond(),(ui.progress.get(),ui.log.get('1.0','end'))

proc=subprocess.Popen(['powershell.exe','-NoProfile','-File','Phase3/fixture.ps1','24'],
                      creationflags=subprocess.CREATE_NO_WINDOW)
try:
    def find():
        return next((w for w in g.choices() if w['pid']==proc.pid and
                     w['title']==f'Pridefall fixture {proc.pid}'),None)
    wait(find,12)
    time.sleep(.45)
    win=find()
    ui.refresh()
    ui.boxes['A'].current(1+ui.targets.index(win))
    ui.goal.insert(0,'Where is the Example checkbox?')
    ui.watch()
    wait(lambda:ui.marker.layer or not ui.job)
    assert ui.marker.layer,ui.progress.get()
    assert 'Example' in ui.progress.get(),ui.progress.get()
    print('PASS guided watch',ui.progress.get(),flush=True)
    def checked():
        return next(r['state'] for r in engine.observe(win,threading.Event())['items'] if r['name']=='Example')
    assert checked()=='Off'
    change=engine.Run('A check Example',{'A':win},model,print,lambda *_:False)
    change.execute()
    wait(lambda:'Example · On' in ui.log.get('1.0','end'))
    ui.stop()
    assert not ui.job and not ui.marker.layer
    print('PASS observed user change and cleared marker',flush=True)
    def auto(script):
        ui.replace(script)
        with patch.object(ui,'review',return_value=True):ui.run(True)
    # Simulate a UI mutation between the visual preview and dispatch.
    stale=engine.observe(win,threading.Event())
    from copy import deepcopy
    newer=deepcopy(stale)
    for r in newer['items']:
        if r['name']=='Example':r['rid']='replaced'
    events=[]
    def acknowledge(kind,val):
        if kind=='preview':val[3].set()
        events.append((kind,val))
    run=live.Auto('A uncheck Example',{'A':win},model,acknowledge,lambda *_:False)
    with patch.object(engine,'observe',side_effect=[stale,newer]),patch.object(g,'bridge') as bridge:
        run.execute()
        bridge.assert_not_called()
    assert 'changed during preview' in events[-1][1]
    auto('A uncheck Example')
    wait(lambda:ui.marker.layer or not ui.job)
    assert ui.marker.layer,ui.progress.get()
    ui.stop()
    wait(lambda:not ui.job)
    assert checked()=='On'
    print('PASS cancelled during preview',flush=True)
    auto('A check Example\nA fill Notes = Local run\nA select Second\nA select Second\nA uncheck Example')
    wait(lambda:not ui.job)
    print(ui.log.get('1.0','end'),flush=True)
    assert ui.progress.get().startswith('Completed 5')
    assert 'Already selected' in ui.log.get('1.0','end')
    assert checked()=='Off'
    auto('A wait Created\nA check Example')
    wait(lambda:'Waiting for Created' in ui.progress.get())
    engine.Run('A click New',{'A':win},model,print,lambda *_:True).execute()
    wait(lambda:not ui.job)
    assert ui.progress.get().startswith('Completed 2'),ui.progress.get()
    assert checked()=='On'
    print('PASS Phase 4 / live Ollama, watch, pulse, change gate, cancel, adaptive waiting, skip and control')
finally:
    ui.stop()
    root.destroy()
    if proc.poll() is None:proc.terminate()
    proc.wait()
