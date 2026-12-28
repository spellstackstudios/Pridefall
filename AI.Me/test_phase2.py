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
    snap=g.scan(win,stop)
    items=snap['items']
    print([(r['kind'],r['name'],r['op']) for r in items],flush=True)
    def idx(name):return next(i for i,r in enumerate(items) if r['name']==name)
    assert not any(r['name']=='Protected' for r in items)
    assert items[idx('Existing')]['op']=='guide'
    print(g.act(snap,idx('Notes'),'Pridefall test',stop),flush=True)
    try:g.act(snap,idx('New'),'',stop)
    except RuntimeError as e:assert 'used' in str(e)
    else:raise AssertionError('replay')
    snap=g.scan(win,stop)
    items=snap['items']
    assert items[idx('Notes')]['op']=='guide'
    i=idx('New')
    print(g.act(snap,i,'',stop),flush=True)
    assert any(r['name']=='Created' for r in g.scan(win,stop)['items'])
    for name in ('Example','Second'):
        snap=g.scan(win,stop)
        items=snap['items']
        print(g.act(snap,idx(name),'',stop),flush=True)
    items=g.scan(win,stop)['items']
    assert items[idx('Example')]['state']=='On'
    assert items[idx('Second')]['op']=='guide'
    print('PASS toggles and tabs')
    print('PASS field, password exclusion, replay, button invocation')
finally:
    if p.poll() is None:p.terminate()
    p.wait()
