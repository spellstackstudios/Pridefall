"""Explicit live checks using real ASR. Never dispatch unmatched microphone input."""
import ctypes,json,os,queue,subprocess,sys,tempfile,time,threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import tkinter as tk
from plugins import discovery,desktop_agent,guide,memory,pilot,task_engine,workflow,websites as web
from voice_trials import PHRASES,normalize
sys.path.insert(0,'AimeePhotoTest')
import flight

def main(mode,ids):
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    ctypes.windll.kernel32.SetThreadExecutionState(2)  # Reset display idle timer for a visible test.
    root=tk.Tk()
    root.withdraw()
    mic=Mock(root=root,mode='idle')
    mic.features.live=False
    mic.audio.token=None
    desk=SimpleNamespace(w=root,mic=mic,c=SimpleNamespace(live=False),open=Mock(),cancel_web=Mock(),web_stop=None)
    desk.c.model=Mock()
    desk.c.model.get.return_value='Ollama / qwen3-vl:4b'
    events=queue.Queue()
    with patch('conversation.Conversation') as v,patch('flight.foreground',return_value=None),patch('flight.watcher.Watcher'):
        v.return_value.events=events
        bar=flight.Flight(desk)
    bar.w.title('Maistro   /   Live voice test   /   Escape to stop')
    stop=threading.Event()
    apps={}
    proc=None
    failed=[]
    def windows():return [w for w in guide.choices() if w['pid']==proc.pid]
    original=discovery.discover
    def find(name,event):
        # Only the fresh windows opened by this test may be used.
        key=pilot.spoken_name(name)
        assert key in apps,'Unexpected app '+name
        return 'window',guide.identity(apps[key]['handle'])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        memory.DB=Path(folder)/'check.db'
        try:
            for name in ('calculator','paint'):
                existing={w['handle'] for w in guide.choices()}
                found=original('open '+name,stop)
                assert len(found)==1
                target=found['A'][1]
                assert target.get('package','').lower().startswith('microsoft.'+('windowscalculator' if name=='calculator' else 'paint')+'_'),'Use a fresh '+name+' only'
                w=desktop_agent.start_app(target,stop)
                assert w['handle'] not in existing
                apps[name]=w
            exe=Path(os.environ['ProgramFiles'])/'Google/Chrome/Application/chrome.exe'
            sites=sorted({a.request.site for i in ids for a in workflow.parse(PHRASES[i]) if a.request})
            proc=subprocess.Popen([str(exe),'--user-data-dir='+folder,'--no-first-run','--no-default-browser-check',
                '--disable-background-networking','--disable-sync','--force-renderer-accessibility','about:blank',
                *[web.Request(site).url for site in sites]])
            time.sleep(6)
            assert len(windows())==1
            desk.web_window=(windows()[0]['handle'],proc.pid)
            root.update()
            def run(info):
                i=info['trial']
                print(info,flush=True)
                assert info['ok'] and normalize(info['text'])==normalize(PHRASES[i]),'No exact speech match'
                actions=workflow.parse(info['text'])
                assert actions and len(actions)==3
                expected=workflow.parse(PHRASES[i])
                assert [normalize(str(x)) for x in actions]==[normalize(str(x)) for x in expected]
                assert bar.voice and bar.active,'Session stopped'
                events.put('~speech')
                events.put('~decoding')
                events.put('='+info['text'])
                events.put('~ready')
                start=time.monotonic()
                previous=None
                while time.monotonic()-start<45:
                    root.update()
                    if not bar.active or not bar.voice or bar.pilot and bar.pilot.pause.is_set():
                        raise InterruptedError('Live test stopped after pause or takeover')
                    current=bar.caption.get()
                    if previous!=current:
                        print(round(time.monotonic()-start,2),current,flush=True)
                        previous=current
                    if events.empty() and not bar.job:break
                    time.sleep(.015)
                assert bar.caption.get().startswith('All ') and ' steps are done.' in bar.caption.get(),bar.caption.get()
                assert not bar.pending,'Asked about an everyday action'
                def rows(key):return task_engine.observe(guide.identity(apps[key]['handle']),stop)['items']
                if i==0:assert guide.api.IsZoomed(apps['calculator']['handle'])
                if i==1:
                    assert any(r['name']=='Pencil' and r['state']=='selected' for r in rows('paint'))
                    assert not guide.api.IsZoomed(apps['calculator']['handle'])
                if i==2:
                    assert any(r['name']=='Display is 15' for r in rows('calculator'))
                    assert guide.api.GetForegroundWindow()==apps['paint']['handle']
                if i==3:assert guide.api.IsZoomed(apps['paint']['handle'])
                if i==4:assert not guide.api.IsZoomed(apps['paint']['handle'])
                print('PASS',i,flush=True)
            def page(url):
                assert url.startswith('https://')
                subprocess.Popen([str(exe),'--user-data-dir='+folder,'--force-renderer-accessibility',url])
            with patch.object(pilot,'find_app',side_effect=find),patch.object(web,'browser_windows',side_effect=windows),patch('os.startfile',side_effect=page),patch('flight.messagebox.askyesno',side_effect=AssertionError('Opened a blocking dialog')):
                cmd=[sys.executable if mode=='--routing' else str(Path('.aime-speech/Scripts/python.exe').resolve()),'-B','-u','-X','utf8','voice_trials.py',mode,*map(str,ids)]
                with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,encoding='utf8',
                        env=dict(os.environ,AIME_TRIAL_GATE='1'),creationflags=subprocess.CREATE_NO_WINDOW) as child:
                    incoming=queue.Queue()
                    def read():
                        for line in child.stdout:
                            if line.startswith('{'):incoming.put(line)
                        incoming.put(None)
                    threading.Thread(target=read,daemon=True).start()
                    try:
                        for n,i in enumerate(ids):
                            if n and mode!='--routing':
                                child.stdin.write('next\n')
                                child.stdin.flush()
                            deadline=time.monotonic()+180
                            while incoming.empty():
                                root.update()
                                if not bar.active or not bar.voice or time.monotonic()>deadline:
                                    raise InterruptedError('Voice session stopped or timed out')
                                time.sleep(.02)
                            line=incoming.get()
                            assert line,'Speech worker exited early'
                            item=json.loads(line)
                            assert item['trial']==i
                            try:run(item)
                            except InterruptedError:raise
                            except Exception as exc:
                                print('FAIL',i,repr(exc),flush=True)
                                failed.append(i)
                                bar.cancel_turn()
                        assert child.wait(timeout=10)==0
                    finally:
                        if child.poll() is None:child.terminate()
        finally:
            if bar.active:bar.close()
            root.destroy()
            for w in list(apps.values())+(windows() if proc else []):
                if any(v['handle']==w['handle'] and v['pid']==w['pid'] for v in guide.choices()):
                    guide.api.PostMessageW(w['handle'],16,0,0)
            if proc:proc.wait(timeout=12)
    if failed:raise SystemExit('Failed: '+str(failed))

if __name__=='__main__':
    if sys.argv[1:3] not in (['--live','--speaker-mic'],['--live','--wav'],['--live','--routing']):raise SystemExit('Use --live with --speaker-mic, --wav or --routing')
    main(sys.argv[2],[int(s) for s in sys.argv[3:]] or list(range(len(PHRASES))))
