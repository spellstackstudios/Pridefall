"""Loopback-only Ollama transport. No pulls, account or remote endpoint."""
import atexit, http.client, json, os, shutil, subprocess, threading, time
from pathlib import Path

STORE = Path(__file__).resolve().parents[2] / 'Models' / 'Ollama'
STANDARD, PRIVATE = 11434, 11439
_lock = threading.Lock()
_child = None
_shared = False        # Another Pridefall program, such as the control panel, already runs the private store.

def request(port, path, body=None, timeout=4):
    if port not in (STANDARD, PRIVATE):
        raise ValueError('Unknown local service')
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=timeout)
    try:
        conn.request('POST' if body is not None else 'GET', path,
                     None if body is None else json.dumps(body), {'Content-Type':'application/json'})
        response = conn.getresponse()
        data = json.load(response)
        if response.status != 200 or 'error' in data:
            raise RuntimeError(data.get('error', 'Local Ollama error'))
        return data
    finally:
        conn.close()

def generate_stream(port,path,payload,partial):
    if port not in (STANDARD,PRIVATE) or path not in ('/api/chat','/api/generate'):
        raise ValueError('Unknown local endpoint')
    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=240)
    parts=[]
    try:
        conn.request('POST',path,json.dumps(dict(payload,stream=True)),{'Content-Type':'application/json'})
        response=conn.getresponse()
        for line in response:
            if not line.strip():continue
            data=json.loads(line)
            if response.status!=200 or data.get('error'):
                raise RuntimeError(data.get('error','Ollama stream failed'))
            piece=data.get('response') or data.get('message',{}).get('content','')
            if piece:
                parts.append(piece)
                partial(piece)
            if data.get('done'):return ''.join(parts).strip()
        raise RuntimeError('Local reply stopped before completion.')
    finally:conn.close()

def tags(port):
    return [m['name'] for m in request(port, '/api/tags', timeout=45)['models']
            if 'cloud' not in m['name'].lower() and not m.get('remote_model') and not m.get('remote_host')]

def check(port, model):
    if model not in tags(port):
        raise RuntimeError('Model unavailable locally. Refresh models.')
    info = request(port,'/api/show',{'model':model},60)
    if info.get('remote_model') or info.get('remote_host'):
        raise RuntimeError('Remote model blocked')
    return info

def stop():
    global _child
    with _lock:
        if _child and _child.poll() is None:
            _child.terminate()
            _child.wait(timeout=5)
        _child = None

atexit.register(stop)

def private():
    global _child, _shared
    if not (STORE / 'manifests').is_dir():
        return []
    with _lock:
        if _shared:
            try:
                return tags(PRIVATE)
            except OSError:
                _shared = False
        if _child is None or _child.poll() is not None:
            exe = Path(os.environ['LOCALAPPDATA'])/'Programs/Ollama/ollama.exe'
            if not exe.exists():
                exe = shutil.which('ollama.exe')
            if not exe:
                raise RuntimeError('Local Ollama executable unavailable')
            env = dict(os.environ, OLLAMA_HOST='127.0.0.1:11439', OLLAMA_MODELS=str(STORE),
                       OLLAMA_NO_CLOUD='1', OLLAMA_NOPRUNE='1', OLLAMA_MAX_LOADED_MODELS='1',
                       OLLAMA_ORIGINS='http://127.0.0.1')
            _child = subprocess.Popen([str(exe),'serve'], creationflags=subprocess.CREATE_NO_WINDOW,
                                      env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(40):
            if _child.poll() is not None:
                try:
                    found = tags(PRIVATE)
                    _shared = True
                    return found
                except OSError:
                    pass
                raise RuntimeError('Private Ollama failed to start. Check port 11439.')
            try:
                return tags(PRIVATE)
            except ConnectionRefusedError:
                time.sleep(.25)
        raise RuntimeError('Private Ollama timed out')

