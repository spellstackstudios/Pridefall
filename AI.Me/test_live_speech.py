"""Live transcription timing with the real recognizer. Audio is generated and fed at speaking speed. No mic or speaker."""
import sys,os,json,time,threading,wave,subprocess,tempfile,types
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1'
if '--child' in sys.argv:
    sys.path.insert(0,'AimeePhotoTest')
    import parakeet_worker as p,numpy as np
    p.model=p.load();p.device=lambda:None
    with wave.open(sys.argv[-1]) as f:
        rate=f.getframerate();x=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype('float32')/32768
    p.sd.query_devices=lambda *a:{'default_samplerate':rate}
    p.transcribe(x[:rate],rate)
    step=rate//25;spoken=len(np.trim_zeros(np.where(abs(x)>.01,x,0)))/rate
    lead=int(rate*.6);x=np.pad(x,(lead,rate*3));x+=np.random.default_rng(1).normal(0,.0002,len(x)).astype('float32')
    class Stream:
        def __init__(self,callback,**k):self.cb=callback
        def __enter__(self):threading.Thread(target=self.send,daemon=True).start()
        def __exit__(self,*a):pass
        def send(self):
            begin=time.perf_counter()
            p.say(f'@start {.6+spoken:.2f}')
            for i in range(0,len(x)-step,step):
                while time.perf_counter()-begin<i/rate:time.sleep(.002)
                self.cb(x[i:i+step,None],step,None,types.SimpleNamespace(input_overflow=False))
    p.sd.InputStream=Stream
    try:p.conversation((threading.Event(),threading.Event()))
    except RuntimeError:pass
else:
    phrase='Open Calculator, then search YouTube for Kendrick Lamar, then maximize it.'
    from plugins import pilot
    with tempfile.TemporaryDirectory() as td:
        wav=str(Path(td)/'a.wav')
        subprocess.run(['powershell.exe','-NoProfile','-File','AimeePhotoTest/voice.ps1'],input=json.dumps(dict(name='Microsoft Zira Desktop',rate=0,text=phrase,wav=wav)).encode(),creationflags=subprocess.CREATE_NO_WINDOW,check=True)
        proc=subprocess.Popen([str(Path('.aime-speech/Scripts/python.exe').resolve()),'-B','-u','-X','utf8',__file__,'--child',wav],stdout=subprocess.PIPE,encoding='utf8')
        begin=None;last='';early=None;partials=0
        for line in proc.stdout:
            line=line.strip();now=time.perf_counter()
            if line.startswith('@start'):begin=now;end=float(line.split()[1])
            if begin:print(f'{now-begin:5.2f}s',line,flush=True)
            if line.startswith('~partial '):
                partials+=1;ready=pilot.head_start(line[9:],last);last=line[9:]
                if ready and early is None:early=now-begin;print('       -> starts',ready,flush=True)
            if line.startswith('='):
                final=now-begin;text=line[1:];break
        proc.kill()
    print(f'speech ended {end:.2f}s, final text {final-end:.2f}s later, first action at {early and round(early,2)}s, {partials} live drafts')
    assert partials>=2 and early and early<end and final-end<1.6 and len(pilot.clauses(text))==3
    print('PASS live words, early start and quick finish')
