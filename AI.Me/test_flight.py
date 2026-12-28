import sys, time, threading, subprocess, tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import tkinter as tk
sys.path.insert(0,'AimeePhotoTest')
from plugins import providers, guide as g, task_engine as e, memory, pilot
pilot.TERMINALS.discard('powershell')      # The fixture window happens to be hosted by PowerShell.
import flight, desk, client, mic_control, face_overlay
root=tk.Tk()
root.withdraw()
errors=[]
root.report_callback_exception=lambda *a:errors.append(a)
proc=subprocess.Popen(['powershell.exe','-NoProfile','-File','Phase5/fixture.ps1','540'],creationflags=subprocess.CREATE_NO_WINDOW)
def wait(fn):
    end=time.monotonic()+70
    while not fn() and time.monotonic()<end and not errors:
        root.update()
        time.sleep(.03)
    assert not errors,errors
    assert fn()
try:
    def find():
        return next((w for w in g.choices() if w['pid']==proc.pid and w['title']==f'Pridefall fixture {proc.pid}'),None)
    wait(find)
    time.sleep(.6)
    win=find()
    with tempfile.TemporaryDirectory() as td:
        memory.DB=Path(td)/'test.sqlite'
        mic=mic_control.Mic(root,client.ReplyAudio())
        providers.start()
        with patch.object(providers,'start',return_value=[providers.VISION]),patch.object(flight,'foreground',return_value=win),patch('os.startfile') as launch:
            show,hide=face_overlay.overlay(root,root.destroy,tk.StringVar(value='Mute'),lambda:None,on_exit=root.destroy,mic=mic)
            mic.pop.withdraw()
            mic.show=lambda *a:None
            mic.reply=lambda v:None
            d=mic.features.desk=desk.Desk(mic)
            with patch.object(mic,'capture') as capture:
                d.entry.insert(0,'Can you see my screen?')
                d.submit()
                capture.assert_called_once()
            with patch('conversation.Conversation') as listener:
                listener.return_value.events.empty.return_value=True
                d.fly()
            f=d.flight
            assert f.target==win
            assert mic.guide_phrase('Open YouTube.')
            wait(lambda:not f.job)
            launch.assert_called_once_with('https://www.youtube.com/')
            print([(r['name'],g.visible(win,r)) for r in e.observe(win,threading.Event())['items']],flush=True)
            f.ask('Point to the New button')
            wait(lambda:not f.job)
            assert f.marker.layer,f.caption.get()
            pilot.bring_front(win['handle'])
            def checked():
                return next(r['state'] for r in e.observe(win,threading.Event())['items'] if r['name']=='Example')
            assert checked()=='Off'
            f.ask('Check Example')
            wait(lambda:not f.job)
            print(f.caption.get(),flush=True)
            assert checked()=='On' and not f.pending
            f.ask('What is the label of the button near the top?')
            wait(lambda:not f.job)
            print(f.caption.get(),flush=True)
            assert 'new' in f.caption.get().lower()
            f.ask('Point to New')
            wait(lambda:not f.job)
            with patch('flight.messagebox.askyesno',return_value=True) as approve,patch.object(flight,'pointer',return_value=(30,30)):
                f.ask('Click that')
                wait(lambda:not f.job)
                assert approve.called and any(r['name']=='Created' for r in e.observe(win,threading.Event())['items']),f.caption.get()
            f.close()
            print('PASS screen question, voice shortcut, pointing, live checkbox, reviewed click, real window vision')
finally:
    root.destroy()
    if proc.poll() is None:proc.terminate()
    proc.wait()
