"""Isolated Windows launch tests. Never use the user's session, mic or shortcut file."""
from pathlib import Path
import subprocess,sys,tempfile,time,uuid
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent/'AimeePhotoTest'))
import launch_session as ls
import mic_control as mc
import client,standalone
from plugins import memory,providers

if len(sys.argv)==5 and sys.argv[1]=='child':
    name,folder,tag=sys.argv[2:]
    path=Path(folder)
    mc.CONFIG=path/'key.txt'
    memory.DB=path/(tag+'.db')
    original=mc.Mic.bound
    def observe(self,value,preferred,startup):
        original(self,value,preferred,startup)
        (path/tag).write_text(value)
    with patch.object(providers,'start',return_value=[providers.VISION]), \
         patch.object(mc.Mic,'bound',observe),patch('tkinter.Toplevel.deiconify',lambda *a:None):
        session=ls.Session(name)
        try:
            standalone.run_session(session)
        finally:
            if tag=='first':time.sleep(.95)
            session.close()
    sys.exit(0)

name='AImeTest-'+uuid.uuid4().hex
procs=[]
with tempfile.TemporaryDirectory() as td:
    root=Path(td)
    config=root/'key.txt'
    config.write_text('Ctrl+Shift+F7')
    def launch(tag):
        p=subprocess.Popen([sys.executable,'-B',__file__,'child',name,td,tag],
                            creationflags=subprocess.CREATE_NO_WINDOW,stderr=subprocess.PIPE)
        procs.append(p)
        return p
    def key(tag,p):
        end=time.monotonic()+18
        while not (root/tag).exists() and time.monotonic()<end:
            if p.poll() is not None:raise AssertionError(p.stderr.read().decode(errors='replace'))
            time.sleep(.05)
        return (root/tag).read_text()
    def finished(p):
        assert p.wait(timeout=10)==0,p.stderr.read()
    try:
        assert mc.api.RegisterHotKey(None,110,*mc.parse(config.read_text()))
        first=launch('first')
        fallback=key('first',first)
        assert fallback!=config.read_text() and config.read_text()=='Ctrl+Shift+F7'
        mc.api.UnregisterHotKey(None,110)
        second=launch('second')
        assert key('second',second)==config.read_text()
        finished(first)
        a,b=launch('third'),launch('fourth')
        finished(second)
        end=time.monotonic()+25
        while time.monotonic()<end and (a.poll() is None and b.poll() is None):time.sleep(.1)
        assert sum(p.poll() is None for p in procs)==1
        remaining,tag=(a,'third') if a.poll() is None else (b,'fourth')
        assert key(tag,remaining)=='Ctrl+Shift+F7'
        probe=ls.Session(name)
        probe.close()
        for p in procs:finished(p)
        assert mc.api.RegisterHotKey(None,111,*mc.parse(config.read_text()))
        mc.api.UnregisterHotKey(None,111)
        print('PASS busy key fallback, preference retained, slow shutdown, concurrent launch, clean release')
    finally:
        mc.api.UnregisterHotKey(None,110)
        for p in procs:
            if p.poll() is None:p.terminate()
            p.wait()
