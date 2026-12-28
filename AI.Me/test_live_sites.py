"""Explicit opt-in only. Run the production browser bridge against public searches."""
import os,sys,time,tempfile,subprocess,tkinter as tk
from pathlib import Path
from unittest.mock import patch,Mock
from types import SimpleNamespace
from plugins import guide,websites as web,memory
sys.path.insert(0,'AimeePhotoTest')
from flight import Flight
from desk import Desk

def test_sites(selected):
    trials={
        'youtube':'Go to the YouTube tab you just opened and search Kendrick Lamar',
        'github':'Search GitHub for ollama',
        'duckduckgo':'Search DuckDuckGo for blue whales',
        'google':'Search Google for blue whales',
        'wikipedia':'Search Wikipedia for stellar evolution',
        'bing':'Search Bing for nebula pictures',
    }
    exe=Path(os.environ['ProgramFiles'])/'Google/Chrome/Application/chrome.exe'
    failed=[]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        memory.DB=Path(profile)/'test.db'
        root=tk.Tk()
        root.withdraw()
        mic=Mock(root=root,mode='idle')
        mic.features.live=False
        desk=SimpleNamespace(w=root,mic=mic,c=SimpleNamespace(live=False),note=Mock(),web_stop=None,cancel_web=Mock(),open=Mock())
        desk.website=lambda text:Desk.website(desk,text)
        with patch('conversation.Conversation') as v,patch('flight.foreground',return_value=None):
            v.return_value.events.empty.return_value=True
            desk.flight=bar=Flight(desk)
        bar.w.withdraw()
        proc=subprocess.Popen([str(exe),'--user-data-dir='+profile,'--no-first-run',
            '--no-default-browser-check','--disable-background-networking','--disable-sync',
            '--force-renderer-accessibility','--window-size=1080,760','about:blank',
            *[web.Request(site).url for site in selected]])
        def windows():
            return [w for w in guide.choices() if w['pid']==proc.pid]
        try:
            time.sleep(6)
            wins=windows()
            assert len(wins)==1,'Expected exactly one new Chrome test window'
            handle=wins[0]['handle']
            desk.web_window=(handle,proc.pid)
            memory.log('Browser','Open YouTube','Requested','youtube')
            # Never navigate a personal window, even if the intended tab is missing.
            with patch.object(web,'browser_windows',side_effect=windows),patch('os.startfile',side_effect=RuntimeError('No matching tab in test profile')):
                for site in selected:
                    start=time.monotonic()
                    try:
                        desk.web_status=''
                        bar.heard(trials[site])
                        while desk.web_stop and time.monotonic()-start<18:
                            root.update()
                            time.sleep(.03)
                        result=desk.web_status
                        print(site,round(time.monotonic()-start,1),result,guide.identity(handle)['title'][:100],flush=True)
                        assert result.startswith('Verified') and web.current(desk)==site and bar.active
                    except Exception as exc:
                        failed.append(site)
                        print(site,'ERROR',str(exc)[:150],flush=True)
        finally:
            bar.close()
            root.destroy()
            for w in windows():guide.api.PostMessageW(w['handle'],16,0,0)
            proc.wait(timeout=12)
    if failed:raise SystemExit('Not verified: '+str(failed))

if __name__=='__main__':
    if sys.argv[1:2]!=['--live']:raise SystemExit('Provide --live and a list of supported sites.')
    test_sites(sys.argv[2:])
