import sys,types,tkinter as tk,ctypes as ct
sys.path.insert(0,'AimeePhotoTest')
from guide_panel import Guide
from unittest.mock import patch
try:ct.windll.user32.SetProcessDpiAwarenessContext(ct.c_void_p(-4))
except AttributeError:pass
import time,threading,subprocess
from plugins import guide as g
from pathlib import Path
stop=threading.Event()
p=subprocess.Popen(['powershell.exe','-NoProfile','-File','Phase2/fixture.ps1'],creationflags=subprocess.CREATE_NO_WINDOW)
try:
    for _ in range(60):
        win=next((r for r in g.choices() if r['pid']==p.pid and r['title']==f'Pridefall fixture {p.pid}'),None)
        if win:break
        time.sleep(.12)
    assert win
    time.sleep(.6)
    root=tk.Tk()
    root.withdraw()
    errors=[]
    root.report_callback_exception=lambda *a:errors.append(a)
    def pump(fn,timeout=25):
        until=time.monotonic()+timeout
        while not fn() and not errors and time.monotonic()<until:
            root.update()
            time.sleep(.02)
        assert not errors,errors
        assert fn(),panel.status.get()
    panel=Guide(types.SimpleNamespace(w=root,c=types.SimpleNamespace(model=tk.StringVar(value='Ollama / qwen3-vl:4b')),note=print))
    panel.open('Where can I create a new document?')
    panel.w.geometry('+510+20')
    panel.pick.current(panel.targets.index(win))
    root.update()
    panel.scan(False)
    pump(lambda:panel.job is None,90)
    print('Guide',panel.status.get(),flush=True)
    assert panel.selection()[2]['name']=='New'
    assert panel.marker.layer
    root.update()
    assert g.visible(win,panel.selection()[2])
    print('Overlay',panel.marker.layer.winfo_rootx(),panel.marker.layer.winfo_rooty(),panel.selection()[2]['box'])
    with patch('tkinter.messagebox.askyesno',return_value=False):
        panel.review()
    assert not panel.snap['spent']
    panel.cancel()
    assert not panel.marker.layer and panel.snap is None
    panel.scan(False)
    panel.cancel()
    assert panel.snap is None
    print('PASS marker, local suggestion, decline and stop')
    assert g.guide_request('Highlight the new button.')=='the new button.'
    assert g.guide_request('tell me a joke') is None
    try:g.locate('unused','Test',[dict(name='Test'),dict(name='Test')])
    except RuntimeError:pass
    else:raise AssertionError('Ambiguous label')
    root.update()
    time.sleep(.35)
    words=g.ocr(win,stop)['items']
    print('OCR',[(r['name'],r['box']) for r in words])
    assert words and all(r['op']=='guide' for r in words)
    snap=g.scan(win,stop)
    i=next(i for i,r in enumerate(snap['items']) if r['name']=='New')
    snap['items'][i]['name']='Changed'
    try:g.act(snap,i,'',stop)
    except RuntimeError as e:assert 'changed' in str(e),e
    else:raise AssertionError('stale control accepted')
    snap=g.scan(win,stop)
    g.window_action(win,'Minimize')
    time.sleep(.35)
    assert g.api.IsIconic(win['handle'])
    try:g.act(snap,i,'',stop)
    except RuntimeError:pass
    else:raise AssertionError('moved window accepted')
    minimized=g.identity(win['handle'])
    g.window_action(minimized,'Restore')
    time.sleep(.35)
    assert not g.api.IsIconic(win['handle'])
    print('PASS stale target and window control')
    root.destroy()
finally:
    if p.poll() is None:p.terminate()
    p.wait()
