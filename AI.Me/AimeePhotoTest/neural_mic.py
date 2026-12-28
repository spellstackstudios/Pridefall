"""Process boundary for local speech. Only open the input on a mic request."""
import subprocess as sp, threading, sys, os
from pathlib import Path
import client as m

import json
MODELS={'parakeet':'NVIDIA Parakeet TDT 0.6B v3  ·  INT8','windows':'Windows Speech  ·  English (US)'}

MODELS.update({
    'parakeet-tdt-0.6b-v2':'NVIDIA Parakeet TDT 0.6B v2',
    'canary-180m-flash':'NVIDIA Canary 180M Flash',
    'whisper-tiny':'OpenAI Whisper Tiny',
    'whisper-base':'OpenAI Whisper Base',
    'whisper-small':'OpenAI Whisper Small',
})
worker_model=None

def selected():
    try:
        data=json.loads(Path(__file__).with_name('microphone.json').read_text(encoding='utf8'))
        if data.get('model') in MODELS:return data['model']
    except (ValueError,OSError):pass
    return 'parakeet' if available() else 'windows'

worker=None
gate=threading.Lock()

def available():
    return (m.ROOT/".aime-speech/Scripts/python.exe").is_file() and (m.ROOT/"speech.ready").is_file() and (m.ROOT/"speech.ready").read_text().strip()=="enabled"

def start():
    if not available(): return None
    global worker,worker_model
    key=selected()
    if key=="windows":return None
    with m.lock:
        if worker_model!=key:
            close()
            worker=None
        if not worker or worker.poll() is not None:
            worker_model=key
            worker=sp.Popen([str(m.ROOT/".aime-speech/Scripts/python.exe"),"-B","-u","-X","utf8",
                             str(Path(__file__).with_name("parakeet_worker.py")),"--resident"],
                            stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,
                            creationflags=m.QUIET,env=dict(os.environ,HF_HUB_OFFLINE="1",AIME_ASR=key))
            worker.loaded=threading.Event()
            worker.failure=''
            def ready(p):
                line=p.stdout.readline().decode('utf8','replace').strip()
                if line!='~loaded':p.failure=line.lstrip('!') or 'Speech worker exited.'
                p.loaded.set()
            threading.Thread(target=ready,args=(worker,),daemon=True).start()
        return worker

def preload():
    if selected()=='windows':
        close()
        return
    try:start()
    except OSError:pass

def status():
    if not worker or worker.poll() is not None:return ''
    if worker.failure:return 'Speech unavailable'
    return 'Speech ready' if worker.loaded.is_set() else 'Loading speech…'

def wait_ready(proc):
    if not proc.loaded.wait(120):raise RuntimeError('Speech model startup timed out.')
    if proc.failure:raise RuntimeError(proc.failure)

def close():
    if worker and worker.poll() is None:
        try:worker.stdin.close()
        except OSError:pass
        worker.terminate()

def dictate():
    with gate:
        proc=start()
        if proc is None and selected()!='windows':raise RuntimeError('Speech model unavailable. Choose Windows Speech in Test dictation.')
        if proc is None:
            return m.run(["powershell.exe","-NoProfile","-NonInteractive","-File",
                          str(Path(__file__).with_name("popup-ear.ps1")),"dictate"],stream=True)
        wait_ready(proc)
        with m.lock:
            if m.interrupt.is_set(): raise InterruptedError()
            m.child=proc
        try:
            proc.stdin.write(b"listen\n")
            proc.stdin.flush()
            for raw in proc.stdout:
                text=raw.decode("utf8","replace").strip()
                if m.interrupt.is_set(): raise InterruptedError()
                if text.startswith("~"):m.notice("partial",text[1:])
                elif text.startswith("="):return text
                elif text.startswith("!"):raise RuntimeError(text[1:])
            if m.interrupt.is_set(): raise InterruptedError()
            raise RuntimeError("Speech worker exited. Check AI.Me voice setup.")
        finally:
            with m.lock:
                if m.child is proc:m.child=None
