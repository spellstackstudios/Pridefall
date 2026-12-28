"""Real Tk, Ollama and disposable desktop targets. No user window receives input."""
import sys, time, threading, subprocess, tempfile, os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import tkinter as tk
from plugins import providers, task_engine as engine, guide as g, discovery as d
sys.path.insert(0,'AimeePhotoTest')
from tasks import Tasks

root=tk.Tk()
root.withdraw()
errors=[]
root.report_callback_exception=lambda *args:errors.append(args)
model=providers.VISION
providers.start()
ui=Tasks(SimpleNamespace(w=root,c=SimpleNamespace(model=tk.StringVar(value='Ollama / '+model))))
def wait(cond,limit=90):
    end=time.monotonic()+limit
    while not cond() and time.monotonic()<end and not errors:
        root.update()
        time.sleep(.02)
    assert not errors,errors
    assert cond(),ui.progress.get()

def execute(goal,check,decline=False):
    ui.goal.delete(0,'end')
    ui.goal.insert(0,goal)
    reviewed=[]
    def review(summary,script,runner):
        print(summary[:240],flush=True)
        reviewed.append(True)
        assert check(runner.wins)
        return not decline
    with patch.object(ui,'review',side_effect=review),patch('tasks.messagebox.askyesno',return_value=False):
        ui.desktop()
        wait(lambda:not ui.job)
    print(ui.progress.get(),ui.editor.get('1.0','end'),flush=True)
    assert reviewed and (decline or ui.progress.get().startswith('Finished'))
    assert all(box.current()<=0 for box in ui.boxes.values())

proc=subprocess.Popen(['powershell.exe','-NoProfile','-File','Phase5/fixture.ps1','24'],
                      creationflags=subprocess.CREATE_NO_WINDOW)
try:
    def find():
        return next((w for w in g.choices() if w['pid']==proc.pid and
                     w['title']==f'Pridefall fixture {proc.pid}'),None)
    wait(find,12)
    time.sleep(.55)
    win=find()
    goal='In '+win['title']+', check Example'
    execute(goal,lambda wins:wins=={'A':win},True)
    execute(goal,lambda wins:wins=={'A':win})
    assert next(r['state'] for r in engine.observe(win,threading.Event())['items'] if r['name']=='Example')=='On'
    with tempfile.TemporaryDirectory(dir='Phase6') as tmp:
        p=Path(tmp).resolve()/'PridefallLab.cs'
        p.write_text('using System.Windows.Forms; public class Lab { [System.STAThread] public static void Main(){var f=new Form();f.Text="Pridefall Lab Test";var t=new Timer();t.Interval=90000;t.Tick+=(s,a)=>f.Close();t.Start();Application.Run(f);} }')
        exe=p.with_suffix('.exe')
        subprocess.run([os.environ['SystemRoot']+r'\Microsoft.NET\Framework64\v4.0.30319\csc.exe','/nologo','/target:winexe','/out:'+str(exe),str(p)],check=True)
        def lab():
            return next((w for w,path,_ in d.live() if path.casefold()==str(exe).casefold()),None)
        try:
            with patch.object(d,'catalog',return_value=[dict(name='PridefallLab',path=str(exe))]):
                execute('Open PridefallLab and maximize it',lambda wins:wins=={'A':engine.app_binding(exe)})
            assert lab() and g.api.IsZoomed(lab()['handle'])
            execute('Restore PridefallLab',lambda wins:wins=={'A':lab()})
            assert not g.api.IsZoomed(lab()['handle'])
        finally:
            if lab():
                engine.Run('A close',{'A':lab()},model,print,lambda *_:True).execute()
                time.sleep(.6)
    print('PASS desktop title discovery, decline, launch, Ollama control and running app reuse')
finally:
    ui.stop()
    root.destroy()
    if proc.poll() is None:proc.terminate()
    proc.wait()
