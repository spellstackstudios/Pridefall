"""Interactive tests. Use only windows opened by this test, never user documents."""
import sys,threading,time,tempfile,os,ctypes
from pathlib import Path
from plugins import discovery,desktop_agent,guide,task_engine,task_plan

def exercise(label,w,bar):
    def action(script):
        assert guide.identity(w['handle'])['pid']==w['pid']
        cur=guide.identity(w['handle'])
        bar.target=cur
        phrase={'maximize':'Can you maximize this window?', 'restore':'Restore it.',
                'select Pencil':'Please pick the Pencil tool.'}.get(script,script)
        bar.heard(phrase)
        assert bar.job,(label,phrase,bar.caption.get())
        start=time.monotonic()
        while bar.job and time.monotonic()-start<25:
            bar.w.update()
            time.sleep(.025)
        result=bar.caption.get()
        print(label,phrase,result,round(time.monotonic()-start,2),flush=True)
        assert not bar.job and result.startswith(('Window state verified','Button invoked','Selection requested','Tool selected')),result
        time.sleep(.3)
    def rows():
        cur=guide.identity(w['handle'])
        return task_engine.observe(cur,threading.Event())['items']
    action('maximize')
    try:
        if label=='Calculator':
            items=rows()
            keys=('Seven','Plus','Eight','Equals')
            assert all(any(r['name']==k and r['op']=='invoke' for r in items) for k in keys),[(r['name'],r['op']) for r in items][:50]
            for name in keys:action('click '+name)
            print('Calculator display',[r['name'] for r in rows() if '15' in r['name']],flush=True)
            assert any('15' in r['name'] for r in rows())
            action('click Clear')
        if label=='Paint':
            items=rows()
            print('Paint top controls',[(r['kind'],r['name'][:30]) for r in items[:12]],flush=True)
            print('Paint tools',[(r['kind'],r['name'],r['op']) for r in items if r['name'] in ('Pencil','Eraser','Brushes','Text','View','Home')],flush=True)
            assert len(items)>5
            previous=next((r for r in items if r['state']=='selected' and r['name'] in ('Brushes','Pencil','Eraser','Text')),None)
            target=next(r for r in items if r['name'] in ('Pencil','Eraser') and r['op']=='select')
            action('select '+target['name'])
            assert any(r['name']==target['name'] and r['state']=='selected' for r in rows())
            if previous:action('select '+previous['name'])
        if label=='File Explorer':
            items=rows()
            print('Explorer test document',[r['name'] for r in items if 'Maistro-check' in r['name']],flush=True)
            target=next(r for r in items if r['name'].startswith('Maistro-check') and r['op']=='select')
            action('select '+target['name'])
            assert any(r['name']==target['name'] and r['state']=='selected' for r in rows())
    finally:action('restore')

def main(labels):
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    import tkinter as tk
    from unittest.mock import Mock,patch
    from plugins import memory
    sys.path.insert(0,'AimeePhotoTest')
    import flight
    root=tk.Tk()
    root.withdraw()
    desk=Mock()
    desk.mic.root=root
    desk.mic.features.live=False
    desk.c.model.get.return_value='Ollama / qwen3-vl:4b'
    desk.website.return_value=False
    with patch('conversation.Conversation') as voice,patch('flight.foreground',return_value=None):
        voice.return_value.events.empty.return_value=True
        bar=flight.Flight(desk)
    bar.pin=True
    bar.w.withdraw()
    stop=threading.Event()
    failed=[]
    for label in labels:
        w=None
        original={i['handle'] for i in guide.choices()}
        with tempfile.TemporaryDirectory(prefix='Maistro-window-',ignore_cleanup_errors=True) as td:
            try:
                if label=='File Explorer':
                    Path(td,'Maistro-check.txt').write_text('Temporary UI check')
                    os.startfile(td)
                    for _ in range(32):
                        time.sleep(.3)
                        w=next((i for i,p,_ in discovery.live() if i['handle'] not in original and Path(p).stem.lower()=='explorer' and Path(td).name in i['title']),None)
                        if w:break
                    assert w,'No separate test window'
                else:
                    assert label in ('Calculator','Paint')
                    goal=task_plan.app_goal('Please open '+label)
                    targets=discovery.discover(goal,stop)
                    assert len(targets)==1
                    target=targets['A'][1]
                    if 'handle' in target:
                        print('Skipping existing window',label,flush=True)
                        continue
                    assert target.get('package','').lower().startswith(('microsoft.windowscalculator_','microsoft.paint_'))
                    w=desktop_agent.start_app(target,stop)
                assert w['handle'] not in original
                time.sleep(1)
                memory.DB=Path(td)/'test.db'
                def confirm(title,detail,**kwargs):
                    return (guide.identity(w['handle'])['pid']==w['pid'] and
                            detail.startswith(guide.identity(w['handle'])['title']+'\n') and
                            any(token in detail for token in ('Seven','Plus','Eight','Equals','Clear','Pencil','Brushes','Eraser','Maistro-check')))
                with patch('flight.messagebox.askyesno',side_effect=confirm):
                    exercise(label,w,bar)
                print('PASS',label,flush=True)
            except Exception as exc:
                failed.append(label)
                print('FAIL',label,repr(exc)[:600],flush=True)
            finally:
                if w and w['handle'] not in original and any(i['handle']==w['handle'] and i['pid']==w['pid'] for i in guide.choices()):
                    guide.api.PostMessageW(w['handle'],16,0,0)
                    time.sleep(.7)
    bar.close()
    root.destroy()
    if failed:raise SystemExit('Failed: '+str(failed))

if __name__=='__main__' and sys.argv[1:2]==['--live']:main(sys.argv[2:])
