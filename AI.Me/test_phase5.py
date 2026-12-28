"""Local agent / real Ollama and disposable Windows controls."""
import sys, time, threading, subprocess
from types import SimpleNamespace
from unittest.mock import patch
import tkinter as tk
from plugins import autopilot, providers, task_engine as engine, guide as g, task_plan as plan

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
    assert cond(),(ui.progress.get(),ui.log.get('1.0','end'))

proc=subprocess.Popen(['powershell.exe','-NoProfile','-File','Phase5/fixture.ps1','24'],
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
    def state():
        return {r['name']:r['state'] or r['op'] for r in engine.observe(win,threading.Event())['items']}
    print(state(),flush=True)
    assert 'Notifications' not in state()
    ui.goal.insert(0,'Fill Notes with Pridefall and check Notifications')
    with patch.object(ui,'review',return_value=False):ui.run(agent=True)
    assert not ui.job
    def run(permission=''):
        def review(summary,script,runner):
            runner.allow_button(permission)
            return True
        with patch.object(ui,'review',side_effect=review),patch('tasks.messagebox.askyesno',return_value=False) as ask:
            ui.run(agent=True)
            runner=ui.runner
            wait(lambda:not ui.job)
            print(ui.editor.get('1.0','end'),ui.log.get('1.0','end'),ask.call_args,flush=True)
            return runner
    agent=run()
    assert state()['Notes']=='guide' and state().get('Notifications')=='On'
    assert ui.progress.get().startswith('Finished')
    try:agent.execute()
    except RuntimeError:pass
    else:raise AssertionError('Replayed')
    ui.goal.delete(0,'end')
    ui.goal.insert(0,'Click New then wait for Created')
    with patch.object(plan,'draft',return_value='A click New'):
        refused=run()
        assert refused.complete==0 and 'New' in state()
    agent=run('A click New')
    assert 'Created' in state() and agent.complete==2
    print('PASS live local planning, adaptive navigation, optional one-click grant and verification')
finally:
    ui.stop()
    root.destroy()
    if proc.poll() is None:proc.terminate()
    proc.wait()
