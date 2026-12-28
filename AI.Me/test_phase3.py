from plugins import task_engine as e,task_plan as plan,guide as g
from pathlib import Path
import subprocess,time,threading
models='qwen3-vl:4b'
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

for bad in ['A shell cmd','A fill Notes = a\nB unknown','A key Enter','E click OK','B paste Notes','A maximize\n'*25]:
    try:plan.parse(bad)
    except ValueError:pass
    else:raise AssertionError('Invalid accepted '+bad)
try:
    a,b=fixture(24),fixture(490)
    wins={'A':a,'B':b}
    log=[]
    def emit(k,v):
        print(k,v,flush=True)
        log.append((k,v))
        if k=='paused':runner.pause.clear()
    runner=e.Run('A read Existing\nB paste Notes\nA pause\n'+plan.EXAMPLE+'\nB minimize\nB restore',wins,models,emit,lambda *_:True)
    runner.execute()
    assert log[-1][0]=='done'
    assert not runner.memory
    try:runner.execute()
    except RuntimeError:pass
    else:raise AssertionError('Replayed')
    runner=e.Run('B read Notes\nB click New',wins,models,emit,lambda *_:False)
    runner.execute()
    assert log[-1][0]=='stopped' and runner.complete==0
    runner=e.Run('B wait Missing\nB click New',wins,models,emit,lambda *_:True)
    threading.Timer(.35,runner.stop.set).start()
    runner.execute()
    assert log[-1][0]=='stopped' and runner.complete==0
    probe=e.Run('B read Notes',wins,models,emit,lambda *_:True)
    probe.perform(plan.Step('B','read','Notes'))
    assert probe.memory=='Keep this'
    probe.memory=''
    runner=e.Run('A left\nB right\nA close',wins,models,emit,lambda *_:True)
    runner.execute()
    assert log[-1][0]=='done'
    print('PASS multi-app, pause, cancel, validation, decline and replay')
finally:
    for proc in procs:
        if proc.poll() is None:proc.terminate()
        proc.wait()
