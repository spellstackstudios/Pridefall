"""Run against a private database and disposable fixture. No speaker playback."""
from pathlib import Path
import time, sys, tempfile, tkinter as tk, subprocess, threading, wave
from types import SimpleNamespace
from unittest.mock import patch
from plugins import memory, task_plan as plan, autopilot, guide, task_engine, providers

sys.path.insert(0,'AimeePhotoTest')
import preferences,client
client.args=SimpleNamespace(headless=False)

def wait(f,limit=18):
    end=time.monotonic()+limit
    while not f() and time.monotonic()<end:
        root.update()
        time.sleep(.03)
    assert f()

def fixture():
    proc=subprocess.Popen(['powershell.exe','-NoProfile','-File','Phase6/fixture.ps1','24'],
                           creationflags=subprocess.CREATE_NO_WINDOW)
    procs.append(proc)
    def find():
        return next((w for w in guide.choices() if w['pid']==proc.pid and w['title']=='Pridefall Workshop'),None)
    wait(find)
    time.sleep(.55)
    return find()

def execute(win):
    events=[]
    def emit(k,v):
        if k=='preview':v[3].set()
        if k in ('done','stopped','log','route'):print(k,v,flush=True)
        events.append((k,v))
    agent=autopilot.Agent(goal,{'A':win},providers.VISION,emit,lambda *_:False)
    agent.execute()
    return agent

with tempfile.TemporaryDirectory() as folder:
    memory.DB=Path(folder)/'memory.sqlite3'
    root=tk.Tk()
    root.withdraw()
    procs=[]
    try:
        mic=SimpleNamespace(audio=client.ReplyAudio(),mode='idle')
        ui=preferences.Preferences(SimpleNamespace(w=root,mic=mic,c=SimpleNamespace(live=False)))
        ui.w.withdraw()
        wait(lambda:ui.picker.current()>=0)
        voices=ui.picker['values']
        print(voices,flush=True)
        assert len(voices)>=3
        samples=[]
        def inspect(path,*_):
            with wave.open(str(path),'rb') as f:
                assert f.getnframes()>1000
                samples.append(f.readframes(f.getnframes()))
        with patch.object(client.motion,'play',side_effect=inspect):
            for i in (1,2):
                ui.picker.current(i)
                ui.preview()
                wait(lambda:mic.audio.token is None)
            ui.rate.set(2)
            ui.save_voice()
            assert client.speech_options()==(voices[2],2)
            mic.audio.play(ui.sample.get(),'Windows')
            wait(lambda:mic.audio.token is None)
        assert len(samples)==3 and samples[0]!=samples[1] and len(samples[1])!=len(samples[2])
        ui.note.insert(0,'My project codename is Nightjar.')
        ui.add()
        assert 'Nightjar' in memory.with_notes('What is my project codename?')
        assert memory.with_notes('Different topic')=='Different topic'
        ui.enabled.set(False)
        ui.change()
        assert memory.with_notes('project')=='project'
        ui.enabled.set(True)
        ui.change()
        subprocess.run([sys.executable,'-B','-c',
            "from plugins import memory as m; from pathlib import Path; import sys; m.DB=Path(sys.argv[1]); assert 'Nightjar' in m.with_notes('codename') and m.setting('rate')=='2'",str(memory.DB)],check=True)
        print('PASS persistent notes, pause, voice preview and synthesis',flush=True)
        providers.start()
        import companion
        while not client.events.empty():client.events.get_nowait()
        companion.Companion.route(None,'Ollama / '+providers.VISION,'What is my project codename? Reply with the name only.',None,1,[])
        kind,payload=client.events.get(timeout=5)
        assert kind=='answer' and 'nightjar' in payload[2].lower(),(kind,payload)
        assert 'Nightjar' not in payload[1]
        print('PASS local Ollama note recall',flush=True)
        goal='Fill Notes with Firebird and check Notifications'
        win=fixture()
        # The first proposal addresses a missing control. The follow-up uses real Ollama.
        with patch.object(plan,'draft',return_value='A check Missing'):
            with patch.object(autopilot,'choose_route',return_value=None):
                assert execute(win).complete==0
        assert 'missing control' in memory.entries('routes')[0]['result']
        with patch.object(plan,'draft',wraps=plan.draft) as draft:
            agent=execute(win)
            assert 'missing control' in draft.call_args.kwargs['correction']
        assert agent.complete==3 and agent.steps[1].label=='Preferences'
        assert 'Firebird' not in memory.entries('routes')[0]['steps']
        assert b'Firebird' not in memory.DB.read_bytes()
        procs[-1].terminate()
        procs[-1].wait()
        other=fixture()
        with patch.object(plan,'draft',side_effect=AssertionError('Cached route should be used')):
            assert execute(other).complete==3
        rows=task_engine.observe(other,threading.Event())['items']
        assert next(r['state'] for r in rows if r['name']=='Notifications')=='On'
        ui.refresh()
        assert ui.plans[0]['good']==2 and ui.plans[0]['bad']==1
        target=plan.Step('A','check','Notifications')
        choice=('navigate',plan.Step('A','select','Preferences'))
        related=memory.Lesson('Check Notifications',{'A':other})
        assert related.suggest(target,[('Preferences',choice)])==choice
        assert related.suggest(target,[]) is None
        assert related.suggest(plan.Step('A','check','Example'),[('Preferences',choice)]) is None
        ui.routes.selection_set(0)
        ui.remove('reject')
        assert related.suggest(target,[('Preferences',choice)]) is None
        with patch.object(plan,'draft',return_value='\n'.join(map(str,agent.steps))):
            assert execute(other).complete==0
        assert not memory.template(plan.parse('A click New'),goal)
        session=memory.Lesson(goal,{'A':other})
        # A later repair must also respect the rejection.
        agent.lesson=session
        try:agent.publish()
        except RuntimeError as exc:assert 'marked wrong' in str(exc)
        else:raise AssertionError('Rejected route was republished')
        with patch('preferences.messagebox.askyesno',return_value=True):ui.clear()
        assert not session.record(agent.steps,'verified')
        assert not memory.entries('routes') and not memory.entries('notes')
        assert client.speech_options()==(voices[2],2)
        print('PASS related-goal tab hints, feedback, local recovery, cross-window route reuse, redaction, rejection and deletion')
    finally:
        root.destroy()
        for proc in procs:
            if proc.poll() is None:proc.terminate()
            proc.wait()
